from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from audit.services import record_audit_event
from catalog.services import get_variant_info
from checkout.sellers import hide_legal_name
from events.models import EventType
from events.services import emit
from integrations.shipping import ShippingProviderError, get_shipping_provider
from inventory.services import restore_committed_stock
from orders.models import Order, OrderLine
from orders.services import (
    get_first_delivered_at,
    get_order_snapshot_for_invoice,
    transition,
)
from payments.services import amount_left_to_refund, credit_refund, issue_refund
from printing.services import check_customer_file
from printing.storage import purge_file_rows, save_private_object
from printing.validators import ModelFileValidationError, validate_image_asset
from returns.models import (
    ReturnPhoto,
    ReturnPolicySettings,
    ReturnRequest,
    WarrantyClaim,
    WarrantyRegistration,
)

MAX_RETURN_PHOTOS = 5
MAX_RETURN_PHOTO_BYTES = 10 * 1024 * 1024


def get_return_policy() -> ReturnPolicySettings:
    policy = ReturnPolicySettings.objects.first()
    if policy is None:
        policy = ReturnPolicySettings.objects.create(
            return_window_days=7,
            eligible_product_types=[
                "printer",
                "scanner",
                "accessory",
                "spare_part",
                "filament",
                "resin",
                "printed_product",
            ],
            allowed_reasons=["defective", "damaged_in_transit", "wrong_item"],
        )
    return policy


def _delivered_at(order_id: int) -> datetime:
    """The courier's delivery time, else when the order became delivered.

    An order without either falls back to its last change.
    """
    from shipping.services import get_courier_delivered_at

    return (
        get_courier_delivered_at(order_id)
        or get_first_delivered_at(order_id)
        or Order.objects.only("updated_at").get(pk=order_id).updated_at
    )


@transaction.atomic
def create_return_request(
    *,
    order_id: int,
    items: list[dict[str, Any]],
    reason: str,
    delivered_at: datetime | None = None,
) -> ReturnRequest:
    """Validate return window & eligible product types, then create ReturnRequest."""
    order_data = get_order_snapshot_for_invoice(order_id)
    if order_data["status"] != Order.STATUS_DELIVERED:
        raise ValidationError("Returns can only be requested for delivered orders.")

    policy = get_return_policy()
    ref_time = delivered_at or _delivered_at(order_id)
    if timezone.now() > ref_time + timedelta(days=policy.return_window_days):
        raise ValidationError(f"Return window of {policy.return_window_days} days has expired.")

    if not items:
        raise ValidationError("Select at least one item to return.")

    eligible_types = {str(t).lower() for t in (policy.eligible_product_types or [])}
    for item in items:
        if not item.get("variant_id"):  # quote/custom line: no catalogue product type to check
            continue
        vid = int(item["variant_id"])
        v_info = get_variant_info(vid)
        if v_info is not None and v_info["product_type"].lower() not in eligible_types:
            raise ValidationError(
                f"Product type '{v_info['product_type']}' is not eligible for return."
            )

    req = ReturnRequest.objects.create(
        order_id=order_id,
        user_id=order_data["user_id"],
        customer_email=order_data["customer_email"],
        items_json=items,
        reason=reason[:255],
        status=ReturnRequest.STATUS_REQUESTED,
    )
    emit(
        EventType.RETURN_REQUESTED,
        req,
        {"order_id": order_id, "order_number": order_data["order_number"], "lines": len(items)},
    )
    from notifications.events import notify_order
    from notifications.models import EmailTemplate

    notify_order(EmailTemplate.EVENT_RETURN_REQUESTED, Order.objects.get(pk=order_id))
    return req


@transaction.atomic
def add_return_photo(*, return_id: int, file_name: str, payload: bytes) -> ReturnPhoto:
    """Store a customer's photo privately while the return is still waiting for a decision."""
    req = ReturnRequest.objects.select_for_update().get(pk=return_id)
    if req.status != ReturnRequest.STATUS_REQUESTED:
        raise ValidationError("Photos can only be added while the return is waiting for review.")
    if req.photos.count() >= MAX_RETURN_PHOTOS:
        raise ValidationError(f"A return can have at most {MAX_RETURN_PHOTOS} photos.")
    try:
        content_type = validate_image_asset(
            original_name=file_name, payload=payload, max_size_bytes=MAX_RETURN_PHOTO_BYTES
        )
        check_customer_file(payload)
    except ModelFileValidationError as exc:
        raise ValidationError(str(exc)) from exc
    name = Path(file_name).name[:255]
    key = f"returns/{req.pk}/{uuid.uuid4().hex}{Path(name).suffix.lower()}"
    save_private_object(key, payload)
    return ReturnPhoto.objects.create(
        return_request=req, storage_key=key, file_name=name, content_type=content_type,
        size_bytes=len(payload),
    )


def purge_old_return_photos(*, older_than: timedelta) -> int:
    """Delete the photos of returns that ended before ``older_than``; the return stays."""
    return purge_file_rows(
        ReturnPhoto.objects.filter(
            return_request__status__in=(
                ReturnRequest.STATUS_REFUNDED,
                ReturnRequest.STATUS_REJECTED,
            ),
            return_request__updated_at__lt=timezone.now() - older_than,
        )
    )


def _returned_lines(order: Order, items: list[dict[str, Any]]) -> list[tuple[OrderLine, int]]:
    """The order lines, with quantities, that a return's items refer to."""
    wanted: dict[int | None, int] = {}
    by_line: dict[int, int] = {}
    for item in items:
        if item.get("line_id"):  # the same product with another text is another line
            line_id = int(item["line_id"])
            by_line[line_id] = by_line.get(line_id, 0) + int(item["quantity"])
            continue
        key = int(item["variant_id"]) if item.get("variant_id") else None
        wanted[key] = wanted.get(key, 0) + int(item["quantity"])
    found = []
    for line in order.lines.all():
        chosen = min(by_line.get(line.pk, 0), line.quantity)
        quantity = min(wanted.get(line.variant_id, 0), line.quantity - chosen)
        if quantity:
            wanted[line.variant_id] -= quantity
        if chosen + quantity:
            found.append((line, chosen + quantity))
    return found


def returned_items(req: ReturnRequest) -> list[tuple[str, Decimal]]:
    """What comes back, as (product and quantity, what the customer paid for it with GST)."""
    order = Order.objects.prefetch_related("lines").get(pk=req.order_id)
    found = []
    for line, quantity in _returned_lines(order, req.items_json):
        paid = line.line_total_inr * quantity / line.quantity
        if order.subtotal_inr:  # its share of the order's discount
            paid -= order.discount_inr * paid / order.subtotal_inr
        paid += paid * line.gst_rate / 100
        name = " - ".join(part for part in (line.name, line.variant_title) if part)
        if line.personal_text:
            name += f" “{line.personal_text}”"
        found.append((f"{name} ({line.sku}) x {quantity}", paid.quantize(Decimal("0.01"))))
    return found


def _return_payload(req: ReturnRequest) -> dict[str, Any]:
    from shipping.models import Shipment
    from shipping.services import DEFAULT_WEIGHT_GRAMS, catalogue_weight_grams, courier_payload

    order = (
        Order.objects.select_related("shipping_address")
        .prefetch_related("lines__variant__product")
        .get(pk=req.order_id)
    )
    parcel = _returned_lines(order, req.items_json)
    sent = Shipment.objects.filter(order_id=order.pk).first()
    weight = catalogue_weight_grams(parcel) or (
        sent.weight_grams if sent else DEFAULT_WEIGHT_GRAMS
    )
    box = sent.dimensions_cm if sent else "20x20x20"
    return {
        **courier_payload(order, parcel, weight_grams=weight, dimensions_cm=box),
        "return_id": req.pk,
    }


def _send_it_back_text(order: Order, items: list[str]) -> str:
    """The same rules as the returns policy page."""
    seller = order.seller
    return "\n".join(
        [
            f"Your return for order {order.order_number} is approved. Please send this back to us:",
            *items,
            "",
            "Send it to:",
            seller.company_name,
            hide_legal_name(seller.address.strip(), seller, seller.PLACE_EMAILS),
            *([f"Phone: {seller.contact_phone}"] if seller.contact_phone else []),
            "",
            "Pack the product in its original box and write the order number on the parcel. Then "
            "reply to this email with the courier's name and the tracking number.",
            "",
            "If the product is defective, damaged or wrong, we pay for the return: send us the "
            "courier's receipt too. If you changed your mind, you pay for it.",
            "",
            "We check the product when it arrives and then email you about the refund.",
        ]
    )


@transaction.atomic
def approve_return_request(
    *,
    return_id: int,
    actor: Any = None,
    customer_sends: bool = False,
) -> ReturnRequest:
    """Approve return, schedule reverse pickup via ShippingProvider, and transition order.

    When the courier refuses, the return stays "requested" and can be approved again. With
    ``customer_sends`` no courier is asked: the email tells the customer where to send the product.
    ``courier_warning`` on the result is something staff still have to do at the courier.
    """
    req = ReturnRequest.objects.select_for_update().get(pk=return_id)
    if req.status != ReturnRequest.STATUS_REQUESTED:
        raise ValidationError("Only requested returns can be approved.")

    order = Order.objects.select_related("seller").get(pk=req.order_id)
    ret_ship: dict[str, str] = {"return_awb": ""}
    if not customer_sends:
        try:
            ret_ship = get_shipping_provider().create_return(
                order.order_number, _return_payload(req)
            )
        except ShippingProviderError as exc:
            raise ValidationError(f"Shipment provider error: {exc}") from exc
    elif not order.seller.address.strip():
        raise ValidationError("Fill in the seller's address first: the customer is told to use it.")
    req.courier_warning = ret_ship.get("warning", "")  # type: ignore[attr-defined]
    req.return_awb = ret_ship["return_awb"]
    req.status = ReturnRequest.STATUS_APPROVED
    req.save(update_fields=["return_awb", "status", "updated_at"])

    transition(
        req.order_id,
        Order.STATUS_RETURN_REQUESTED,
        actor=actor,
        reason=f"Return #{req.pk} approved{', the customer sends it' if customer_sends else ''}",
    )
    record_audit_event(
        action="update",
        model_name="returns.ReturnRequest",
        object_id=str(req.pk),
        actor=actor,
        new_values={"status": req.status, "return_awb": req.return_awb},
    )
    from notifications.events import notify_order, queue_email
    from notifications.models import EmailTemplate

    if customer_sends:
        queue_email(
            recipients=[order.customer_email],
            subject=f"Return approved for order {order.order_number}",
            body=_send_it_back_text(order, [name for name, _ in returned_items(req)]),
        )
        return req
    notify_order(
        EmailTemplate.EVENT_RETURN_APPROVED,
        Order.objects.get(pk=req.order_id),
        return_awb=req.return_awb,
    )
    return req


@transaction.atomic
def inspect_and_decide_return(
    *,
    return_id: int,
    decision: str,
    refund_amount_inr: Decimal = Decimal("0.00"),
    restock_approved: bool = False,
    notes: str = "",
    actor: Any = None,
    bank_reference: str = "",
) -> ReturnRequest:
    """Record inspection, optionally restock, issue refund + credit note, and update order.

    An order paid by bank transfer is paid back by bank first; ``bank_reference`` records it.
    """
    req = ReturnRequest.objects.select_for_update().get(pk=return_id)
    if req.status not in (ReturnRequest.STATUS_APPROVED, ReturnRequest.STATUS_RECEIVED):
        raise ValidationError("Return must be approved or received before inspection.")

    if decision == "reject":
        req.status = ReturnRequest.STATUS_REJECTED
        req.decision_notes = notes[:255]
        req.save(update_fields=["status", "decision_notes", "updated_at"])
        transition(
            req.order_id, Order.STATUS_DELIVERED, actor=actor, reason=f"Return #{req.pk} rejected"
        )
        from notifications.events import notify_order
        from notifications.models import EmailTemplate

        # decision_notes are for staff: the email asks the customer to reply instead.
        notify_order(EmailTemplate.EVENT_RETURN_REJECTED, Order.objects.get(pk=req.order_id))
        return req

    if decision not in ("full_refund", "partial_refund"):
        raise ValidationError("Invalid inspection decision.")

    order_data = get_order_snapshot_for_invoice(req.order_id)
    target_amount = (
        Decimal(str(order_data["total_inr"])) if decision == "full_refund" else refund_amount_inr
    )

    refund = issue_refund(
        order_id=req.order_id,
        amount_inr=target_amount,
        idempotency_key=f"return:{req.pk}:{decision}",
        reason=notes or f"Return #{req.pk} {decision}",
        return_request_id=req.pk,
        bank_reference=bank_reference,
    )

    credit_refund(
        refund,
        reason=notes or f"Return #{req.pk} {decision}",
        items=[name for name, _ in returned_items(req)],
    )

    if restock_approved:
        # Lock order: inventory.services.
        for item in sorted(req.items_json, key=lambda i: int(i.get("variant_id") or 0)):
            if not item.get("variant_id"):  # quote/custom line: nothing to restock
                continue
            restore_committed_stock(
                variant_id=int(item["variant_id"]),
                quantity=int(item["quantity"]),
                reference_id=f"RET-{req.pk}",
                movement_type="customer_return",
                order_number=str(order_data["order_number"]),
            )

    req.restock_approved = restock_approved
    req.refund_amount_inr = target_amount
    req.decision_notes = notes[:255]
    req.status = ReturnRequest.STATUS_REFUNDED
    req.save()

    transition(
        req.order_id, Order.STATUS_RETURNED, actor=actor, reason=f"Return #{req.pk} inspected"
    )
    # A part refund leaves the order *returned*; its payment shows *partially refunded* (PROD-029,
    # owner 2026-12-21). Only when nothing paid is left does the order become *refunded*.
    if amount_left_to_refund(req.order_id) <= 0:
        transition(
            req.order_id, Order.STATUS_REFUNDED, actor=actor, reason=f"Refunded INR {target_amount}"
        )
    record_audit_event(
        action="update",
        model_name="returns.ReturnRequest",
        object_id=str(req.pk),
        actor=actor,
        new_values={
            "status": req.status,
            "refund_amount_inr": str(target_amount),
            "restock_approved": restock_approved,
        },
    )
    return req


def register_warranty(
    *,
    order_id: int,
    variant_id: int,
    serial_number: str,
    customer_email: str,
    user_id: int | None = None,
    warranty_months: int = 12,
    purchased_at: datetime | None = None,
) -> WarrantyRegistration:
    p_at = purchased_at or timezone.now()
    expires_at = p_at + timedelta(days=30 * warranty_months)
    return WarrantyRegistration.objects.create(
        user_id=user_id,
        customer_email=customer_email.strip().lower(),
        order_id=order_id,
        variant_id=variant_id,
        serial_number=serial_number.strip().upper(),
        warranty_months=warranty_months,
        purchased_at=p_at,
        expires_at=expires_at,
    )


@transaction.atomic
def register_customer_warranty(
    *, order: Order, variant_id: int, serial_number: str, customer_email: str
) -> WarrantyRegistration:
    """Register a product the customer bought. Its warranty length comes from the catalogue."""
    if order.status in (Order.STATUS_PENDING_PAYMENT, Order.STATUS_CANCELLED):
        raise ValidationError("A warranty can be registered once the order is paid.")
    line = order.lines.filter(variant_id=variant_id).select_related("variant__product").first()
    if line is None or line.variant is None:
        raise ValidationError("This product is not part of the order.")
    serial = serial_number.strip().upper()
    if not serial:
        raise ValidationError("serial_number is required.")
    if WarrantyRegistration.objects.filter(serial_number=serial).exists():
        raise ValidationError("This serial number is already registered.")
    return register_warranty(
        order_id=order.pk,
        variant_id=variant_id,
        serial_number=serial,
        customer_email=customer_email,
        user_id=order.user_id,
        warranty_months=line.variant.product.warranty_months,
    )


def file_warranty_claim(
    *,
    serial_number: str,
    issue_description: str,
    user_id: int | None = None,
) -> WarrantyClaim:
    """With `user_id` (a customer's request) only that customer's registrations count."""
    registrations = WarrantyRegistration.objects.filter(serial_number=serial_number.strip().upper())
    if user_id is not None:
        registrations = registrations.filter(user_id=user_id)
    reg = registrations.first()
    if reg is None:
        raise ValidationError("Serial number is not registered for warranty.")
    if timezone.now() > reg.expires_at:
        raise ValidationError("Warranty period has expired for this serial number.")
    return WarrantyClaim.objects.create(
        registration=reg,
        issue_description=issue_description,
        status=WarrantyClaim.STATUS_SUBMITTED,
        shipping_charge_inr=get_return_policy().warranty_shipping_inr,
    )
