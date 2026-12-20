from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from promotions.models import Coupon, CouponRedemption

PAISA = Decimal("0.01")

_sqlite_coupon_guard = threading.Lock()
_sqlite_coupon_locks: dict[str, threading.Lock] = {}


def _get_coupon_lock(code: str) -> threading.Lock:
    key = code.strip().upper()
    with _sqlite_coupon_guard:
        if key not in _sqlite_coupon_locks:
            _sqlite_coupon_locks[key] = threading.Lock()
        return _sqlite_coupon_locks[key]


@dataclass(frozen=True)
class CartLineInput:
    variant_id: int
    line_total_inr: Decimal
    category_slug: str = ""
    brand_slug: str = ""
    parent_category_slug: str = ""


@dataclass(frozen=True)
class CouponResult:
    valid: bool
    reason: str
    discount_inr: Decimal = Decimal("0.00")
    free_shipping: bool = False
    line_discounts: dict[int, Decimal] = field(default_factory=dict)


def _round_paisa(amount: Decimal) -> Decimal:
    return amount.quantize(PAISA, rounding=ROUND_HALF_UP)


def apply_coupon(
    *,
    lines: list[CartLineInput],
    coupon: Coupon,
    user_id: int | None = None,
    customer_email: str = "",
    now: datetime | None = None,
    user_redemption_count: int | None = None,
) -> CouponResult:
    """Pure coupon evaluation with exact-paisa proportional line discount spread."""
    current_time = now or timezone.now()

    if not coupon.is_active:
        return CouponResult(valid=False, reason="Coupon is inactive.")
    if current_time < coupon.valid_from or current_time > coupon.valid_until:
        return CouponResult(valid=False, reason="Coupon is expired or not yet active.")
    if coupon.total_limit is not None and coupon.times_redeemed >= coupon.total_limit:
        return CouponResult(valid=False, reason="Coupon total usage limit reached.")

    if user_redemption_count is None:
        if user_id is not None:
            user_redemption_count = CouponRedemption.objects.filter(
                coupon=coupon, user_id=user_id, status=CouponRedemption.STATUS_ACTIVE
            ).count()
        elif customer_email:
            user_redemption_count = CouponRedemption.objects.filter(
                coupon=coupon,
                customer_email__iexact=customer_email.strip(),
                status=CouponRedemption.STATUS_ACTIVE,
            ).count()
        else:
            user_redemption_count = 0

    if user_redemption_count >= coupon.per_user_limit:
        return CouponResult(valid=False, reason="Per-user coupon usage limit reached.")

    excluded_cats = {str(s).lower() for s in (coupon.excluded_category_slugs or [])}
    excluded_brands = {str(s).lower() for s in (coupon.excluded_brand_slugs or [])}

    eligible_lines = [
        line
        for line in lines
        if line.category_slug.lower() not in excluded_cats
        and line.parent_category_slug.lower() not in excluded_cats
        and line.brand_slug.lower() not in excluded_brands
        and line.line_total_inr > Decimal("0.00")
    ]
    if not eligible_lines:
        return CouponResult(valid=False, reason="No eligible items in cart for this coupon.")

    eligible_subtotal = sum((line.line_total_inr for line in eligible_lines), Decimal("0.00"))
    if eligible_subtotal < coupon.min_cart_value_inr:
        return CouponResult(
            valid=False,
            reason=f"Minimum eligible cart value of ₹{coupon.min_cart_value_inr} required.",
        )

    if coupon.discount_type == Coupon.TYPE_FREE_SHIPPING:
        return CouponResult(
            valid=True,
            reason="Free shipping applied.",
            discount_inr=Decimal("0.00"),
            free_shipping=True,
            line_discounts={line.variant_id: Decimal("0.00") for line in lines},
        )

    if coupon.discount_type == Coupon.TYPE_PERCENTAGE:
        raw_discount = eligible_subtotal * coupon.value / Decimal("100")
        total_discount = min(eligible_subtotal, _round_paisa(raw_discount))
    elif coupon.discount_type == Coupon.TYPE_FIXED:
        total_discount = min(eligible_subtotal, _round_paisa(coupon.value))
    else:
        return CouponResult(valid=False, reason="Unsupported coupon type.")

    line_discounts: dict[int, Decimal] = {line.variant_id: Decimal("0.00") for line in lines}
    allocated = Decimal("0.00")
    for idx, line in enumerate(eligible_lines):
        if idx == len(eligible_lines) - 1:
            part = total_discount - allocated
        else:
            part = _round_paisa(total_discount * line.line_total_inr / eligible_subtotal)
            allocated += part
        line_discounts[line.variant_id] = part

    return CouponResult(
        valid=True,
        reason="Coupon applied.",
        discount_inr=total_discount,
        free_shipping=False,
        line_discounts=line_discounts,
    )


def redeem_coupon(
    *,
    code: str,
    lines: list[CartLineInput],
    order_id: int,
    user_id: int | None = None,
    customer_email: str = "",
) -> CouponResult:
    """Atomically lock coupon row, validate, and record CouponRedemption on order placement."""
    normalized_code = code.strip().upper()

    def _do_redeem() -> CouponResult:
        with transaction.atomic():
            locked = Coupon.objects.select_for_update().filter(code=normalized_code).first()
            if locked is None:
                raise ValidationError("Coupon code not found.")
            result = apply_coupon(
                lines=lines,
                coupon=locked,
                user_id=user_id,
                customer_email=customer_email,
            )
            if not result.valid:
                raise ValidationError(result.reason)

            CouponRedemption.objects.create(
                coupon=locked,
                order_id=order_id,
                user_id=user_id,
                customer_email=customer_email.strip().lower(),
                discount_inr=result.discount_inr,
                status=CouponRedemption.STATUS_ACTIVE,
            )
            locked.times_redeemed += 1
            locked.save(update_fields=["times_redeemed"])
            return result

    if connection.vendor == "sqlite":
        with _get_coupon_lock(normalized_code):
            return _do_redeem()
    return _do_redeem()


@transaction.atomic
def release_coupon_redemption(*, order_id: int) -> int:
    """Release active coupon redemptions if an order is cancelled before payment."""
    redemptions = list(
        CouponRedemption.objects.select_for_update().filter(
            order_id=order_id, status=CouponRedemption.STATUS_ACTIVE
        )
    )
    count = 0
    for r in redemptions:
        coupon = Coupon.objects.select_for_update().get(pk=r.coupon_id)
        coupon.times_redeemed = max(0, coupon.times_redeemed - 1)
        coupon.save(update_fields=["times_redeemed"])
        r.status = CouponRedemption.STATUS_RELEASED
        r.save(update_fields=["status"])
        count += 1
    return count


def get_coupon_by_code(code: str) -> Coupon | None:
    return Coupon.objects.filter(code=code.strip().upper()).first()


def serialize_coupon_result(result: CouponResult) -> dict[str, Any]:
    return {
        "valid": result.valid,
        "reason": result.reason,
        "discount_inr": str(result.discount_inr),
        "free_shipping": result.free_shipping,
        "line_discounts": {str(k): str(v) for k, v in result.line_discounts.items()},
    }
