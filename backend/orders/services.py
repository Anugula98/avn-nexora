from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from audit.services import record_audit_event
from cart.models import Cart
from cart.services import (
    add_or_update_cart_item,
    clear_cart_items,
    get_cart_summary,
    pieces_by_variant,
)
from catalog.services import get_variants_by_ids
from common.queueing import enqueue
from events.models import EventType
from events.services import emit
from inventory.services import commit_reservation, restore_committed_stock
from orders.models import (
    Order,
    OrderAddress,
    OrderLine,
    OrderNote,
    OrderStatusHistory,
    SalesChannel,
)

#: The session key with the number of the order that this browser placed last.
UNPAID_ORDER_KEY = "unpaid_order"

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    Order.STATUS_PENDING_PAYMENT: {Order.STATUS_PAID, Order.STATUS_CANCELLED},
    Order.STATUS_PAID: {Order.STATUS_PROCESSING, Order.STATUS_CANCELLED, Order.STATUS_REFUNDED},
    Order.STATUS_PROCESSING: {Order.STATUS_SHIPPED, Order.STATUS_CANCELLED},
    Order.STATUS_SHIPPED: {Order.STATUS_DELIVERED, Order.STATUS_RETURN_REQUESTED},
    Order.STATUS_DELIVERED: {Order.STATUS_RETURN_REQUESTED},
    Order.STATUS_RETURN_REQUESTED: {Order.STATUS_RETURNED, Order.STATUS_DELIVERED},
    Order.STATUS_RETURNED: {Order.STATUS_REFUNDED},
    Order.STATUS_CANCELLED: set(),
    Order.STATUS_REFUNDED: set(),
}


#: Custom prints are plastic goods that we make from our own material (GST 18%).
CUSTOM_PRINT_HSN = "3926"


def get_default_channel() -> SalesChannel:
    """The channel of an order that names none: the website."""
    channel, _ = SalesChannel.objects.get_or_create(
        code=SalesChannel.WEBSITE,
        defaults={"name": "Website", "type": SalesChannel.Type.WEB},
    )
    return channel


def emit_order_placed(order: Order, *, actor: Any = None) -> None:
    emit(
        EventType.ORDER_PLACED,
        order,
        {
            "order_number": order.order_number,
            "channel": order.channel.code,
            "total_inr": order.total_inr,
        },
        actor=actor,
    )


#: Status changes that other parts of the system are told about.
EVENT_FOR_STATUS = {
    Order.STATUS_PAID: EventType.ORDER_PAID,
    Order.STATUS_CANCELLED: EventType.ORDER_CANCELLED,
}


@transaction.atomic
def attach_guest_orders(*, user: Any) -> int:
    """Give a customer the guest orders placed with their email address; returns how many.

    Only for an address the customer has proved they own (a verified email): anybody can type
    somebody else's address at sign-up.
    """
    if not getattr(user, "is_email_verified", False) or not user.email:
        return 0
    orders = Order.objects.select_for_update().filter(
        user__isnull=True, customer_email__iexact=user.email.strip()
    )
    numbers = sorted(orders.values_list("order_number", flat=True))
    if not numbers:
        return 0
    Order.objects.filter(order_number__in=numbers, user__isnull=True).update(user=user)
    record_audit_event(
        action="update",
        model_name="orders.Order",
        object_id=",".join(numbers)[:100],
        actor=user,
        old_values={"user": None},
        new_values={"user": user.pk, "orders": numbers, "reason": "guest orders, email verified"},
    )
    return len(numbers)


@transaction.atomic
def transition(
    order_id: int,
    to_status: str,
    *,
    actor: Any = None,
    reason: str = "",
) -> Order:
    """Enforce allowed order status transitions, write history and audit log."""
    order = Order.objects.select_for_update().get(pk=order_id)
    from_status = order.status
    allowed = ALLOWED_TRANSITIONS.get(from_status, set())
    if from_status == Order.STATUS_PENDING_PAYMENT and to_status == Order.STATUS_PROCESSING:
        from b2b.services import is_credit_order

        if is_credit_order(order.pk):  # the one case of going on without payment
            allowed = {*allowed, to_status}
    if to_status not in allowed:
        raise ValidationError(f"Illegal status transition from '{from_status}' to '{to_status}'.")

    order.status = to_status
    order.save(update_fields=["status", "updated_at"])

    actor_id = actor.pk if actor is not None and getattr(actor, "is_authenticated", False) else None
    actor_email = (
        getattr(actor, "email", "")
        if actor is not None and getattr(actor, "is_authenticated", False)
        else ""
    )

    OrderStatusHistory.objects.create(
        order=order,
        from_status=from_status,
        to_status=to_status,
        actor_id=actor_id,
        actor_email=actor_email,
        reason=reason[:255],
    )
    record_audit_event(
        action="update",
        model_name="orders.Order",
        object_id=str(order.pk),
        actor=actor,
        actor_email=actor_email,
        old_values={"status": from_status},
        new_values={"status": to_status, "reason": reason},
    )
    if to_status in EVENT_FOR_STATUS:
        emit(
            EVENT_FOR_STATUS[to_status],
            order,
            {
                "order_number": order.order_number,
                "from_status": from_status,
                "total_inr": order.total_inr,
            },
            actor=actor,
        )
    if to_status == Order.STATUS_SHIPPED:
        from b2b.services import is_credit_order

        if is_credit_order(order.pk):  # others got their invoice when they paid (PROD-054)
            from invoices.tasks import issue_invoice_for_order_task

            enqueue(issue_invoice_for_order_task, order.pk)
    from notifications.events import notify_order_status

    notify_order_status(order, to_status, from_status=from_status, reason=reason)
    return order


def _customer_name(actor: Any, address_data: dict[str, str]) -> str:
    full_name = str(getattr(actor, "full_name", "") or "").strip()
    return (full_name or str(address_data.get("recipient_name", "")).strip())[:150]


@transaction.atomic
def create_order_from_cart(
    *,
    cart: Any,
    customer_email: str,
    address_data: dict[str, str],
    user_id: int | None = None,
    actor: Any = None,
    discount_inr: Decimal = Decimal("0.00"),
    tax_inr: Decimal = Decimal("0.00"),
    shipping_inr: Decimal = Decimal("0.00"),
    total_inr: Decimal | None = None,
    estimated_days: int | None = None,
    channel: SalesChannel | None = None,
) -> Order:
    """Create an order from a reserved cart and commit stock in one transaction."""
    summary = get_cart_summary(cart)
    items = summary["items"]
    if not items:
        raise ValidationError("Cart is empty.")

    variant_ids = [int(i["variant_id"]) for i in items]
    variants_map = get_variants_by_ids(variant_ids)
    subtotal = Decimal(str(summary["subtotal_inr"]))
    computed_total = (
        total_inr if total_inr is not None else (subtotal - discount_inr + tax_inr + shipping_inr)
    )

    expected_delivery = (
        timezone.localdate() + timedelta(days=estimated_days)
        if estimated_days is not None
        else None
    )
    order = Order.objects.create(
        user_id=user_id,
        channel=channel or get_default_channel(),
        customer_name=_customer_name(actor, address_data),
        customer_email=customer_email.strip().lower(),
        subtotal_inr=subtotal,
        discount_inr=discount_inr,
        tax_inr=tax_inr,
        shipping_inr=shipping_inr,
        total_inr=computed_total,
        estimated_days=estimated_days,
        expected_delivery_date=expected_delivery,
    )

    OrderAddress.objects.create(
        order=order,
        recipient_name=address_data["recipient_name"],
        phone=address_data["phone"],
        line1=address_data["line1"],
        line2=address_data.get("line2", ""),
        city=address_data["city"],
        state=address_data["state"],
        pin_code=address_data["pin_code"],
    )

    from b2b.services import get_effective_unit_prices

    pieces = pieces_by_variant((int(i["variant_id"]), int(i["quantity"])) for i in items)
    unit_prices = get_effective_unit_prices(
        {
            vid: (quantity, Decimal(str(variants_map[vid]["price_inr"])))
            for vid, quantity in pieces.items()
            if vid in variants_map
        },
        user_id=user_id,
    )
    owner_key = cart.owner_key()
    for item in items:
        vid = int(item["variant_id"])
        qty = int(item["quantity"])
        v = variants_map.get(vid)
        if not v or not v["is_active"]:
            raise ValidationError(f"Variant #{vid} is unavailable.")

        unit_price = unit_prices[vid]
        OrderLine.objects.create(
            order=order,
            variant_id=vid,
            sku=str(v["sku"]),
            name=str(v["product_name"]),
            variant_title=str(v["title"]),
            personal_text=str(item["personal_text"]),
            quantity=qty,
            unit_price_inr=unit_price,
            gst_rate=Decimal(str(v["gst_rate"])),
            hsn_code=str(v["hsn_code"]),
            line_total_inr=unit_price * qty,
        )

    # Not in cart order: two carts with the same products the other way round would block each
    # other (lock order: inventory.services).
    for vid, quantity in sorted(pieces.items()):
        commit_reservation(
            owner_key=owner_key,
            variant_id=vid,
            quantity=quantity,
            reference_id=order.order_number,
        )

    OrderStatusHistory.objects.create(
        order=order,
        from_status="",
        to_status=Order.STATUS_PENDING_PAYMENT,
        actor_id=user_id,
        actor_email=customer_email.strip().lower(),
        reason="Order created",
    )
    record_audit_event(
        action="create",
        model_name="orders.Order",
        object_id=str(order.pk),
        actor=actor,
        actor_email=customer_email.strip().lower(),
        new_values={
            "order_number": order.order_number,
            "channel": order.channel.code,
            "total_inr": str(order.total_inr),
        },
    )
    emit_order_placed(order, actor=actor)
    clear_cart_items(cart.pk)
    return order


@transaction.atomic
def create_order_from_quote(
    *,
    user_id: int,
    customer_email: str,
    address_data: dict[str, str],
    quote_number: str,
    item_name: str,
    variant_title: str,
    quantity: int,
    subtotal_inr: Decimal,
    gst_rate: Decimal,
    tax_inr: Decimal,
    shipping_inr: Decimal,
    total_inr: Decimal,
    actor: Any = None,
    channel: SalesChannel | None = None,
) -> Order:
    """Create a pending_payment Order for an accepted custom print quotation."""
    order = Order.objects.create(
        user_id=user_id,
        channel=channel or get_default_channel(),
        customer_name=_customer_name(actor, address_data),
        customer_email=customer_email.strip().lower(),
        subtotal_inr=subtotal_inr,
        discount_inr=Decimal("0.00"),
        tax_inr=tax_inr,
        shipping_inr=shipping_inr,
        total_inr=total_inr,
    )
    OrderAddress.objects.create(
        order=order,
        recipient_name=address_data["recipient_name"],
        phone=address_data["phone"],
        line1=address_data["line1"],
        line2=address_data.get("line2", ""),
        city=address_data["city"],
        state=address_data["state"],
        pin_code=address_data["pin_code"],
    )
    unit_price = (subtotal_inr / Decimal(quantity)).quantize(Decimal("0.01"))
    OrderLine.objects.create(
        order=order,
        variant_id=None,  # not a catalogue item
        sku=f"QUOTE-{quote_number}"[:64],
        name=item_name[:200],
        variant_title=variant_title[:150],
        quantity=quantity,
        unit_price_inr=unit_price,
        gst_rate=gst_rate,
        hsn_code=CUSTOM_PRINT_HSN,
        line_total_inr=subtotal_inr,
    )
    OrderStatusHistory.objects.create(
        order=order,
        from_status="",
        to_status=Order.STATUS_PENDING_PAYMENT,
        actor_id=user_id,
        actor_email=customer_email.strip().lower(),
        reason=f"Order created from quote {quote_number}",
    )
    record_audit_event(
        action="create",
        model_name="orders.Order",
        object_id=str(order.pk),
        actor=actor,
        actor_email=customer_email.strip().lower(),
        new_values={
            "order_number": order.order_number,
            "quote_number": quote_number,
            "channel": order.channel.code,
            "total_inr": str(order.total_inr),
        },
    )
    emit_order_placed(order, actor=actor)
    return order


@transaction.atomic
def add_order_note(*, order_id: int, body: str, actor: Any) -> OrderNote:
    """Save a note for staff. Notes are kept: a wrong one is corrected by the next."""
    note = OrderNote.objects.create(
        order_id=order_id, body=body.strip(), author_email=getattr(actor, "email", "")
    )
    record_audit_event(
        action="add_note", model_name="orders.Order", object_id=str(order_id), actor=actor
    )
    return note


def get_first_delivered_at(order_id: int) -> datetime | None:
    """When the order first became delivered. A rejected return sets that status again."""
    return (
        OrderStatusHistory.objects.filter(order_id=order_id, to_status=Order.STATUS_DELIVERED)
        .order_by("created_at", "id")
        .values_list("created_at", flat=True)
        .first()
    )


def get_order_basic_by_id(order_id: int) -> dict[str, Any]:
    order = Order.objects.get(pk=order_id)
    return {"id": order.pk, "order_number": order.order_number, "status": order.status}


def get_order_by_id(order_id: int) -> Order:
    return Order.objects.get(pk=order_id)


def list_orders_for_user_ids(user_ids: list[int]) -> list[dict[str, Any]]:
    """Return summary orders placed by the given user IDs (for B2B org isolation)."""
    if not user_ids:
        return []
    orders = (
        Order.objects.filter(user_id__in=user_ids)
        .select_related("channel")
        .order_by("-created_at")
    )
    return [
        {
            "id": o.pk,
            "order_number": o.order_number,
            "user_id": o.user_id,
            "channel": o.channel.code,
            "status": o.status,
            "total_inr": str(o.total_inr),
            "created_at": o.created_at.isoformat(),
        }
        for o in orders
    ]


@transaction.atomic
def cancel_order(
    order_id: int,
    *,
    actor: Any = None,
    reason: str = "Cancelled before shipment",
) -> Order:
    """Cancel an order before shipment and restore committed stock exactly once.

    Its print jobs that have not started are cancelled too; started ones are left for staff.

    A paid order is refunded in full once the cancellation has committed, so a payment provider
    problem cannot block the cancellation: finance is flagged and can retry from Django admin.
    """
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status == Order.STATUS_CANCELLED:
        return order

    unpaid = order.status == Order.STATUS_PENDING_PAYMENT
    order = transition(order.pk, Order.STATUS_CANCELLED, actor=actor, reason=reason)
    if unpaid:  # the customer can use the coupon for the next order
        from promotions.services import release_coupon_redemption

        release_coupon_redemption(order_id=order.pk)
    for line in order.lines.order_by("variant_id", "pk"):  # lock order: inventory.services
        if line.variant_id is None:  # quote/custom line: never took catalogue stock
            continue
        restore_committed_stock(
            variant_id=line.variant_id,
            quantity=line.quantity,
            reference_id=order.order_number,
        )
    from manufacturing.services import cancel_print_jobs_for_order
    from payments.services import auto_refund_cancelled_order

    cancel_print_jobs_for_order(order_id=order.pk, actor=actor)

    transaction.on_commit(lambda: auto_refund_cancelled_order(order.pk))
    return order


def get_unpaid_order(*, user: Any = None, order_number: str = "") -> Order | None:
    """The newest order that still waits for an online payment by this visitor.

    ``order_number``: the order that this browser placed, kept in its session, also for guests.
    """
    from b2b.services import company_order_ids

    mine = Q(order_number=order_number) if order_number else Q(pk__in=[])
    if user is not None and getattr(user, "is_authenticated", False):
        mine |= Q(user_id=user.pk)
    return (
        Order.objects.filter(mine, status=Order.STATUS_PENDING_PAYMENT)
        .exclude(pk__in=company_order_ids(on_credit=True))
        .exclude(pk__in=company_order_ids(on_credit=False))
        .select_related("shipping_address", "channel", "seller")
        .prefetch_related("lines__variant__product__media_links__media_asset", "status_history")
        .order_by("-created_at", "-pk")
        .first()
    )


@transaction.atomic
def return_order_to_cart(*, order_id: int, cart: Cart, actor: Any = None) -> list[str]:
    """Cancel an unpaid order and put its products back in the cart.

    Returns the names of what could not go back. Refuses an order that was paid in the meantime.
    """
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status != Order.STATUS_PENDING_PAYMENT:
        raise ValidationError("This order no longer waits for payment, so it was not changed.")
    lines = list(order.lines.order_by("variant_id", "pk"))  # lock order: inventory.services
    if any(line.variant_id is None for line in lines):
        raise ValidationError("A custom print cannot go back to the cart.")
    cancel_order(order.pk, actor=actor, reason="Customer changed the order before paying")
    missed = []
    for line in lines:
        try:
            with transaction.atomic():
                add_or_update_cart_item(
                    cart=cart,
                    variant_id=int(line.variant_id or 0),
                    quantity=line.quantity,
                    personal_text=line.personal_text or None,
                    add=True,
                )
        except ValidationError:
            missed.append(line.name)
    return missed


def get_order_for_lookup(
    *,
    order_number: str,
    user: Any = None,
    email: str = "",
    token: str = "",
) -> Order | None:
    """Resolve an order only if authenticated owner, matching email, or matching token."""
    order = (
        Order.objects.select_related("shipping_address", "channel")
        .prefetch_related("lines__variant__product__media_links__media_asset", "status_history")
        .filter(order_number=order_number)
        .first()
    )
    if order is None:
        return None

    if user is not None and getattr(user, "is_authenticated", False):
        if order.user_id == user.pk:
            return order

    # Bytes: compare_digest refuses text that is not ASCII.
    if token and secrets.compare_digest(token.encode(), order.lookup_token.encode()):
        return order

    if email and email.strip().lower() == order.customer_email.lower():
        return order

    return None


def get_order_snapshot_for_invoice(order_id: int) -> dict[str, Any]:
    """Return full order + lines + address snapshot for invoicing without exposing models."""
    order = (
        Order.objects.select_related("shipping_address").prefetch_related("lines").get(pk=order_id)
    )
    addr = getattr(order, "shipping_address", None)
    return {
        "id": order.pk,
        "order_number": order.order_number,
        "user_id": order.user_id,
        "customer_email": order.customer_email,
        "status": order.status,
        "subtotal_inr": order.subtotal_inr,
        "discount_inr": order.discount_inr,
        "tax_inr": order.tax_inr,
        "shipping_inr": order.shipping_inr,
        "total_inr": order.total_inr,
        "address": {
            "recipient_name": addr.recipient_name if addr else "",
            "phone": addr.phone if addr else "",
            "line1": addr.line1 if addr else "",
            "line2": addr.line2 if addr else "",
            "city": addr.city if addr else "",
            "state": addr.state if addr else "Karnataka",
            "pin_code": addr.pin_code if addr else "",
        },
        "lines": [
            {
                "sku": line.sku,
                "name": line.name,
                "variant_title": line.variant_title,
                "personal_text": line.personal_text,
                "quantity": line.quantity,
                "unit_price_inr": line.unit_price_inr,
                "gst_rate": line.gst_rate,
                "hsn_code": line.hsn_code,
                "line_total_inr": line.line_total_inr,
            }
            for line in order.lines.all()
        ],
    }


def can_change_address(order: Order) -> bool:
    """Until the order is packed. A company's order goes where its purchase order says."""
    from b2b.services import get_company_order_terms
    from shipping.models import Shipment

    return (
        order.status in (Order.STATUS_PENDING_PAYMENT, Order.STATUS_PAID)
        and not Shipment.objects.filter(order_id=order.pk).exists()
        and order.pk not in get_company_order_terms([order.pk])
    )


def change_delivery_address(*, order: Order, address: dict[str, str], actor: Any) -> Order:
    """The customer sends an order somewhere else. The price stays; the expected day may move."""
    from shipping.services import estimate_delivery_for_pin, order_lead_time_days, parcel_for

    too_late = "This order is already being packed. Please contact us to change the address."
    if not can_change_address(order):
        raise ValidationError(too_late)
    old = order.shipping_address
    if order.tax_inr and address["state"] != old.state:  # the kind of GST depends on the state
        raise ValidationError(
            "The state of this order cannot be changed any more. Please contact us, "
            "or cancel the order and place it again."
        )
    data: dict[str, Any] = {"shipping_address": address}
    if address["pin_code"] != old.pin_code:
        # Asks the courier, so before the order is locked.
        estimate = estimate_delivery_for_pin(
            address["pin_code"],
            weight_grams=parcel_for(order)[0] or 1000,
            lead_time_days=order_lead_time_days(order),
        )
        if not estimate["serviceable"]:
            raise ValidationError(estimate["reason"])
        data["estimated_days"] = estimate["estimated_days"]
        data["expected_delivery_date"] = estimate["expected_delivery_date"]
    before = ", ".join(
        part
        for part in (
            old.recipient_name, old.phone, old.line1, old.line2, old.city,
            f"{old.state} {old.pin_code}",
        )
        if part
    )
    with transaction.atomic():
        locked = Order.objects.select_for_update(of=("self",)).get(pk=order.pk)
        if not can_change_address(locked):  # packed in the meantime
            raise ValidationError(too_late)
        updated = update_order_details(order_id=order.pk, data=data, actor=actor)
        add_order_note(
            order_id=order.pk,
            body=f"The customer changed the delivery address. It was: {before}",
            actor=actor,
        )
    return updated


@transaction.atomic
def update_order_details(
    *,
    order_id: int,
    data: dict[str, Any],
    actor: Any = None,
) -> Order:
    """Update editable OMS order fields (customer name, delivery estimate, shipping address)."""
    # of=("self",): PostgreSQL refuses FOR UPDATE on the nullable side of the LEFT JOIN
    # to shipping_address. Locking the order row is enough to serialise edits.
    order = (
        Order.objects.select_for_update(of=("self",))
        .select_related("shipping_address")
        .get(pk=order_id)
    )
    old_values: dict[str, Any] = {}
    new_values: dict[str, Any] = {}
    order_fields: list[str] = []

    if "customer_name" in data:
        val = str(data["customer_name"] or "").strip()[:150]
        if val != order.customer_name:
            old_values["customer_name"] = order.customer_name
            new_values["customer_name"] = val
            order.customer_name = val
            order_fields.append("customer_name")

    if "estimated_days" in data:
        est = data["estimated_days"]
        if est != order.estimated_days:
            old_values["estimated_days"] = order.estimated_days
            new_values["estimated_days"] = est
            order.estimated_days = est
            order_fields.append("estimated_days")
            if est is not None and "expected_delivery_date" not in data:
                new_date = timezone.localdate() + timedelta(days=int(est))
                old_values["expected_delivery_date"] = (
                    order.expected_delivery_date.isoformat()
                    if order.expected_delivery_date
                    else None
                )
                new_values["expected_delivery_date"] = new_date.isoformat()
                order.expected_delivery_date = new_date
                order_fields.append("expected_delivery_date")

    if "expected_delivery_date" in data:
        dt = data["expected_delivery_date"]
        if dt != order.expected_delivery_date:
            old_values["expected_delivery_date"] = (
                order.expected_delivery_date.isoformat() if order.expected_delivery_date else None
            )
            new_values["expected_delivery_date"] = dt.isoformat() if dt else None
            order.expected_delivery_date = dt
            order_fields.append("expected_delivery_date")

    if order_fields:
        order_fields.append("updated_at")
        order.save(update_fields=order_fields)

    if addr_data := data.get("shipping_address"):
        addr = getattr(order, "shipping_address", None)
        if addr is None:
            raise ValidationError("This order has no shipping address to update.")
        addr_fields: list[str] = []
        for field in ("recipient_name", "phone", "line1", "line2", "city", "state", "pin_code"):
            if field in addr_data:
                new_val = str(addr_data[field] or "").strip()
                cur_val = getattr(addr, field)
                if new_val != cur_val:
                    old_values[f"shipping_address.{field}"] = cur_val
                    new_values[f"shipping_address.{field}"] = new_val
                    setattr(addr, field, new_val)
                    addr_fields.append(field)
        if addr_fields:
            addr.save(update_fields=addr_fields)

    if new_values:
        record_audit_event(
            action="update_order_details",
            model_name="orders.Order",
            object_id=str(order.pk),
            actor=actor,
            old_values=old_values,
            new_values=new_values,
        )

    return (
        Order.objects.select_related("shipping_address", "channel", "seller")
        .prefetch_related("lines__variant__product__media_links__media_asset", "status_history")
        .get(pk=order.pk)
    )
