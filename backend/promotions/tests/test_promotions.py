from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_CUSTOMER, ROLE_MARKETING, ensure_rbac_groups
from audit.models import AuditLog
from common.testing import make_order
from promotions.models import Coupon
from promotions.services import (
    CartLineInput,
    apply_coupon,
    redeem_coupon,
    release_coupon_redemption,
)

pytestmark = pytest.mark.django_db(transaction=True)


def _make_coupon(**kwargs: object) -> Coupon:
    now = timezone.now()
    defaults: dict[str, object] = {
        "code": "SAVE10",
        "discount_type": Coupon.TYPE_PERCENTAGE,
        "value": Decimal("10.00"),
        "valid_from": now - timedelta(days=1),
        "valid_until": now + timedelta(days=1),
        "min_cart_value_inr": Decimal("0.00"),
        "per_user_limit": 2,
    }
    defaults.update(kwargs)
    return Coupon.objects.create(**defaults)


def test_coupon_types_expiry_min_value_and_exclusions() -> None:
    lines = [
        CartLineInput(1, Decimal("1000.00"), category_slug="filaments", brand_slug="esun"),
        CartLineInput(2, Decimal("500.00"), category_slug="printers", brand_slug="bambu"),
    ]

    # Percentage
    pct = _make_coupon(code="PCT10", discount_type=Coupon.TYPE_PERCENTAGE, value=Decimal("10.00"))
    res = apply_coupon(lines=lines, coupon=pct)
    assert res.valid is True
    assert res.discount_inr == Decimal("150.00")

    # Fixed amount
    fix = _make_coupon(code="FIX200", discount_type=Coupon.TYPE_FIXED, value=Decimal("200.00"))
    res_fix = apply_coupon(lines=lines, coupon=fix)
    assert res_fix.valid is True
    assert res_fix.discount_inr == Decimal("200.00")

    # Free shipping
    ship = _make_coupon(
        code="FREESHIP", discount_type=Coupon.TYPE_FREE_SHIPPING, value=Decimal("0.00")
    )
    res_ship = apply_coupon(lines=lines, coupon=ship)
    assert res_ship.valid is True
    assert res_ship.free_shipping is True
    assert res_ship.discount_inr == Decimal("0.00")

    # Expired
    exp = _make_coupon(
        code="EXPIRED",
        valid_from=timezone.now() - timedelta(days=5),
        valid_until=timezone.now() - timedelta(days=1),
    )
    assert apply_coupon(lines=lines, coupon=exp).valid is False

    # Min cart value
    high_min = _make_coupon(code="MIN5000", min_cart_value_inr=Decimal("5000.00"))
    assert apply_coupon(lines=lines, coupon=high_min).valid is False

    # Category & brand exclusions
    excl = _make_coupon(
        code="NOPRN",
        discount_type=Coupon.TYPE_PERCENTAGE,
        value=Decimal("10.00"),
        excluded_category_slugs=["printers"],
    )
    res_excl = apply_coupon(lines=lines, coupon=excl)
    assert res_excl.valid is True
    assert res_excl.discount_inr == Decimal("100.00")
    assert res_excl.line_discounts[2] == Decimal("0.00")

    # Per-user limit
    assert apply_coupon(lines=lines, coupon=pct, user_redemption_count=2).valid is False


def test_discount_per_line_sums_exactly_with_no_paise_lost() -> None:
    lines = [
        CartLineInput(1, Decimal("333.33")),
        CartLineInput(2, Decimal("333.33")),
        CartLineInput(3, Decimal("333.34")),
    ]
    coupon = _make_coupon(code="EXACT", discount_type=Coupon.TYPE_FIXED, value=Decimal("100.00"))
    res = apply_coupon(lines=lines, coupon=coupon)
    assert res.valid is True
    assert sum(res.line_discounts.values(), Decimal("0.00")) == res.discount_inr


def test_concurrent_redemptions_and_release() -> None:
    coupon = _make_coupon(code="ONELEFT", total_limit=1, per_user_limit=5)
    lines = [CartLineInput(1, Decimal("1000.00"))]
    order_ids = [make_order().pk for _ in range(2)]

    def attempt(idx: int) -> bool:
        try:
            redeem_coupon(
                code=coupon.code,
                lines=lines,
                order_id=order_ids[idx],
                user_id=200 + idx,
            )
            return True
        except ValidationError:
            return False
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, range(2)))

    assert sum(results) == 1
    coupon.refresh_from_db()
    assert coupon.times_redeemed == 1

    # Release redemption
    winning_order_id = order_ids[0] if results[0] else order_ids[1]
    released = release_coupon_redemption(order_id=winning_order_id)
    assert released == 1
    coupon.refresh_from_db()
    assert coupon.times_redeemed == 0


def test_customer_gets_403_on_coupon_admin_endpoints() -> None:
    ensure_rbac_groups()
    cust = User.objects.create_user(
        email="cust2b@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    cust.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    mkt = User.objects.create_user(
        email="mkt2b@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    mkt.groups.add(Group.objects.get(name=ROLE_MARKETING))

    c_client = APIClient()
    c_client.force_authenticate(user=cust)
    assert c_client.get("/api/v1/admin/promotions/coupons/").status_code == 403

    m_client = APIClient()
    m_client.force_authenticate(user=mkt)
    now = timezone.now()
    res = m_client.post(
        "/api/v1/admin/promotions/coupons/",
        {
            "code": "MKT20",
            "discount_type": "percentage",
            "value": "20.00",
            "valid_from": (now - timedelta(days=1)).isoformat(),
            "valid_until": (now + timedelta(days=7)).isoformat(),
        },
        format="json",
    )
    assert res.status_code == 201
    assert AuditLog.objects.filter(model_name="promotions.Coupon").exists()
