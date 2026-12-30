from __future__ import annotations

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from cart.services import get_cart_summary, missing_personal_text, pieces_by_variant
from catalog.services import get_variants_by_ids
from checkout.models import CheckoutSession
from checkout.sellers import get_default_seller
from checkout.tax import PAISA, TaxLineInput, calculate_gst_for_lines
from integrations.shipping import ShippingProvider, get_shipping_provider
from orders.models import Order
from orders.services import create_order_from_cart
from promotions.services import (
    CartLineInput,
    apply_coupon,
    get_coupon_by_code,
    redeem_coupon,
)
from shipping.areas import delivery_area_problem, free_delivery_from
from shipping.services import (
    DEFAULT_WEIGHT_GRAMS,
    ask_courier,
    days_until_sent,
    price_without_courier,
)


class CheckoutChangedError(Exception):
    """Raised when price or stock changed between session creation and confirmation."""

    def __init__(self, changes: list[str], session: CheckoutSession) -> None:
        self.changes = changes
        self.session = session
        super().__init__("Cart prices or stock changed; please review and confirm.")


def _cart_weight_grams(
    items: list[dict[str, Any]], variants_map: dict[int, dict[str, Any]]
) -> int:
    """Weight to price the delivery for. If a product has no weight, at least the default 1 kg."""
    total = 0
    incomplete = False
    for item in items:
        weight = variants_map[int(item["variant_id"])]["weight_grams"]
        if weight:
            total += int(weight) * int(item["quantity"])
        else:
            incomplete = True
    return max(total, DEFAULT_WEIGHT_GRAMS) if incomplete else total


def _totals_by_variant(items: list[dict[str, Any]]) -> dict[int, Decimal]:
    totals: dict[int, Decimal] = {}
    for item in items:
        variant_id = int(item["variant_id"])
        totals[variant_id] = totals.get(variant_id, Decimal("0.00")) + Decimal(
            str(item["line_total_inr"])
        )
    return totals


def _discounts_by_line(
    items: list[dict[str, Any]], by_variant: dict[int, Decimal]
) -> list[Decimal]:
    """Each line's part of the discount that a coupon gives its product, to the paisa."""
    value_left, discount_left = _totals_by_variant(items), dict(by_variant)
    parts = []
    for item in items:
        variant_id, value = int(item["variant_id"]), Decimal(str(item["line_total_inr"]))
        left = discount_left.get(variant_id, Decimal("0.00"))
        # The last line of a product takes all that is left, so nothing is lost by rounding.
        part = (
            (left * value / value_left[variant_id]).quantize(Decimal("0.01"), ROUND_HALF_UP)
            if value_left[variant_id]
            else Decimal("0.00")
        )
        value_left[variant_id] -= value
        discount_left[variant_id] = left - part
        parts.append(part)
    return parts


def _compute_session_totals(
    *,
    cart: Any,
    buyer_state: str,
    pin_code: str,
    coupon_code: str,
    user_id: int | None,
    customer_email: str,
    shipping_provider: ShippingProvider,
) -> dict[str, Any]:
    summary = get_cart_summary(cart)
    items = summary["items"]
    if not items:
        raise ValidationError("Cart is empty.")
    if problem := missing_personal_text(items):
        raise ValidationError(problem)

    variants_map = get_variants_by_ids([int(i["variant_id"]) for i in items])

    if problem := delivery_area_problem(pin_code):
        raise ValidationError(problem)
    weight_grams = _cart_weight_grams(items, variants_map)
    try:
        svc, rates = ask_courier(shipping_provider, pin_code, weight_grams=weight_grams)
        if not svc.serviceable:
            raise ValidationError(svc.reason)
        shipping_inr = rates[0].rate_inr if rates else Decimal("0.00")
        estimated_days = rates[0].estimated_days if rates else svc.estimated_days
    except OSError:  # the courier is down: the same price as on the product page
        shipping_inr = price_without_courier(weight_grams)
        estimated_days = 5
    subtotal_inr = Decimal(str(summary["subtotal_inr"]))
    free_from = free_delivery_from()
    # Before any coupon and with GST, as the cart shows it.
    with_gst = sum(
        (
            (
                Decimal(str(i["line_total_inr"])) * (100 + Decimal(str(i["gst_rate"]))) / 100
            ).quantize(Decimal("0.01"), ROUND_HALF_UP)
            for i in items
        ),
        Decimal("0.00"),
    )
    if free_from is not None and with_gst >= free_from:
        shipping_inr = Decimal("0.00")
    # The parcel leaves when the slowest product is ready.
    slowest = max(int(variants_map[int(i["variant_id"])]["lead_time_days"]) for i in items)
    estimated_days += days_until_sent(slowest)

    promo_lines = [
        CartLineInput(
            variant_id=variant_id,
            line_total_inr=line_total,
            category_slug=variants_map[variant_id]["category_slug"],
            parent_category_slug=variants_map[variant_id]["parent_category_slug"],
            brand_slug=variants_map[variant_id]["brand_slug"],
        )
        for variant_id, line_total in _totals_by_variant(items).items()
    ]

    discount_inr = Decimal("0.00")
    line_discounts: dict[int, Decimal] = {}
    if coupon_code.strip():
        coupon = get_coupon_by_code(coupon_code)
        if coupon is None:
            raise ValidationError("Coupon code not found.")
        c_res = apply_coupon(
            lines=promo_lines,
            coupon=coupon,
            user_id=user_id,
            customer_email=customer_email,
        )
        if not c_res.valid:
            raise ValidationError(c_res.reason)
        discount_inr = c_res.discount_inr
        line_discounts = c_res.line_discounts
        if c_res.free_shipping:
            shipping_inr = Decimal("0.00")

    tax_lines = [
        TaxLineInput(
            variant_id=int(i["variant_id"]),
            line_total_inr=Decimal(str(i["line_total_inr"])),
            discount_inr=line_discount,
            gst_rate=Decimal(str(variants_map[int(i["variant_id"])]["gst_rate"])),
        )
        for i, line_discount in zip(items, _discounts_by_line(items, line_discounts), strict=True)
    ]
    seller = get_default_seller()
    tax = calculate_gst_for_lines(
        lines=tax_lines,
        seller_state=seller.state_code,
        buyer_state=buyer_state,
        shipping_inr=shipping_inr,
    )

    total_inr = subtotal_inr - discount_inr + tax.total_tax_inr + shipping_inr
    pieces = pieces_by_variant((int(i["variant_id"]), int(i["quantity"])) for i in items)
    snapshot = {
        str(i["variant_id"]): {
            "price_inr": str(i["unit_price_inr"]),
            "stock_status": str(i["stock_status"]),
            "quantity": pieces[int(i["variant_id"])],
            "name": ", ".join(filter(None, (str(i["product_name"]), str(i["title"])))),
        }
        for i in items
    }

    return {
        "subtotal_inr": subtotal_inr,
        "discount_inr": discount_inr,
        "cgst_inr": tax.cgst_inr,
        "sgst_inr": tax.sgst_inr,
        "igst_inr": tax.igst_inr,
        "tax_inr": tax.total_tax_inr,
        "shipping_inr": shipping_inr,
        "total_inr": total_inr,
        "estimated_days": estimated_days,
        "price_snapshot": snapshot,
        "promo_lines": promo_lines,
    }


def create_checkout_session(
    *,
    cart: Any,
    customer_email: str,
    address_data: dict[str, str],
    coupon_code: str = "",
    user_id: int | None = None,
    shipping_provider: ShippingProvider | None = None,
) -> CheckoutSession:
    provider = shipping_provider or get_shipping_provider()
    pin_code = address_data["pin_code"].strip()
    totals = _compute_session_totals(
        cart=cart,
        buyer_state=address_data["state"],
        pin_code=pin_code,
        coupon_code=coupon_code,
        user_id=user_id,
        customer_email=customer_email,
        shipping_provider=provider,
    )

    return CheckoutSession.objects.create(
        cart_id=cart.pk,
        user_id=user_id,
        customer_email=customer_email.strip().lower(),
        address_json=address_data,
        pin_code=pin_code,
        coupon_code=coupon_code.strip().upper(),
        subtotal_inr=totals["subtotal_inr"],
        discount_inr=totals["discount_inr"],
        cgst_inr=totals["cgst_inr"],
        sgst_inr=totals["sgst_inr"],
        igst_inr=totals["igst_inr"],
        tax_inr=totals["tax_inr"],
        shipping_inr=totals["shipping_inr"],
        total_inr=totals["total_inr"],
        estimated_days=totals["estimated_days"],
        price_snapshot=totals["price_snapshot"],
    )


def confirm_checkout_session(
    *,
    session_token: str,
    cart: Any,
    acknowledge_changes: bool = False,
    actor: Any = None,
    shipping_provider: ShippingProvider | None = None,
) -> Order:
    """Re-validate cart, coupon, and stock, then idempotently create the Order."""
    provider = shipping_provider or get_shipping_provider()

    changed_error: CheckoutChangedError | None = None
    with transaction.atomic():
        session = CheckoutSession.objects.select_for_update().get(
            session_token=session_token, cart_id=cart.pk,
        )
        if session.status == CheckoutSession.STATUS_CONFIRMED and session.confirmed_order_id:
            return Order.objects.get(pk=session.confirmed_order_id)

        totals = _compute_session_totals(
            cart=cart,
            buyer_state=str(session.address_json.get("state", "")),
            pin_code=session.pin_code,
            coupon_code=session.coupon_code,
            user_id=session.user_id,
            customer_email=session.customer_email,
            shipping_provider=provider,
        )

        old_snap = session.price_snapshot
        new_snap = totals["price_snapshot"]
        changes: list[str] = []
        for vid, new_info in new_snap.items():
            old_info = old_snap.get(vid)
            name = new_info["name"]
            if not old_info:
                changes.append(f"{name} was added to the cart.")
            else:
                if old_info["price_inr"] != new_info["price_inr"]:
                    changes.append(
                        f"{name}: the price changed from ₹{old_info['price_inr']} "
                        f"to ₹{new_info['price_inr']}."
                    )
                if new_info["stock_status"] != "in_stock":
                    changes.append(f"{name} is out of stock.")

        # For example the delivery charge, when the courier went down or came back in between.
        if not changes and totals["total_inr"].quantize(PAISA) != session.total_inr:
            changes.append(
                f"The total changed from ₹{session.total_inr} to ₹{totals['total_inr']}."
            )

        if changes and not acknowledge_changes:
            session.subtotal_inr = totals["subtotal_inr"]
            session.discount_inr = totals["discount_inr"]
            session.cgst_inr = totals["cgst_inr"]
            session.sgst_inr = totals["sgst_inr"]
            session.igst_inr = totals["igst_inr"]
            session.tax_inr = totals["tax_inr"]
            session.shipping_inr = totals["shipping_inr"]
            session.total_inr = totals["total_inr"]
            session.estimated_days = totals["estimated_days"]
            session.price_snapshot = new_snap
            session.save()
            changed_error = CheckoutChangedError(changes, session)
        else:
            order = create_order_from_cart(
                cart=cart,
                customer_email=session.customer_email,
                address_data=session.address_json,
                user_id=session.user_id,
                actor=actor,
                discount_inr=totals["discount_inr"],
                tax_inr=totals["tax_inr"],
                shipping_inr=totals["shipping_inr"],
                total_inr=totals["total_inr"],
                estimated_days=totals["estimated_days"],
            )

            if session.coupon_code:
                redeem_coupon(
                    code=session.coupon_code,
                    lines=totals["promo_lines"],
                    order_id=order.pk,
                    user_id=session.user_id,
                    customer_email=session.customer_email,
                )

            session.status = CheckoutSession.STATUS_CONFIRMED
            session.confirmed_order_id = order.pk
            session.save(update_fields=["status", "confirmed_order_id", "updated_at"])
            return order

    if changed_error is not None:
        raise changed_error
    raise RuntimeError("Unreachable")


@transaction.atomic
def purge_old_checkout_sessions(*, older_than: timedelta) -> int:
    """Delete checkout sessions (address, e-mail, prices) last changed before ``older_than``.

    A confirmed one is no longer needed: its order keeps its own copy of the address and prices.
    """
    deleted, _ = CheckoutSession.objects.filter(
        updated_at__lt=timezone.now() - older_than
    ).delete()
    return deleted
