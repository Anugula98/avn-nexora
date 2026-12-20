"""Delivery price follows the cart's weight (PROD-092); coupon exclusions apply (PROD-083)."""

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from catalog.models import Brand, Category, Product, ProductVariant
from checkout.models import Seller
from integrations.shipping import FakeShippingProvider
from inventory.models import Warehouse
from inventory.services import adjust_stock
from orders.models import Order
from promotions.models import Coupon, CouponRedemption

pytestmark = pytest.mark.django_db

ADDRESS = {
    "recipient_name": "A",
    "phone": "9999999999",
    "line1": "MG Rd",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pin_code": "560001",
}


def _variant(
    name: str,
    *,
    weight: int | None = None,
    brand: str = "brand-a",
    category: str = "cat-a",
    parent: str = "",
) -> ProductVariant:
    Seller.objects.get_or_create(defaults={"state_name": "Karnataka", "state_code": "29"})
    above = Category.objects.get_or_create(slug=parent, defaults={"name": parent})[0]
    product = Product.objects.create(
        name=name,
        slug=name,
        product_type="filament",
        brand=Brand.objects.get_or_create(slug=brand, defaults={"name": brand})[0],
        category=Category.objects.get_or_create(
            slug=category, defaults={"name": category, "parent": above if parent else None}
        )[0],
        weight_grams=weight,
    )
    variant = ProductVariant.objects.create(
        product=product, sku=f"SKU-{name}", title="Std", price_inr=Decimal("1000.00")
    )
    warehouse = Warehouse.objects.get_or_create(
        code="WX-1",
        defaults={
            "name": "BLR", "city": "Bengaluru", "state": "Karnataka", "pin_code": "560001",
        },
    )[0]
    adjust_stock(variant_id=variant.pk, warehouse=warehouse, quantity_delta=20)
    return variant


def _session(
    client: APIClient, lines: list[tuple[ProductVariant, int]], coupon: str = ""
) -> Any:
    for variant, quantity in lines:
        res = client.post(
            "/api/v1/cart/items/", {"variant_id": variant.pk, "quantity": quantity}, format="json"
        )
        assert res.status_code == 200, res.json()
    return client.post(
        "/api/v1/checkout/sessions/",
        {"customer_email": "w@avnnexora.in", "coupon_code": coupon, "address": ADDRESS},
        format="json",
    )


def _coupon(**kwargs: Any) -> Coupon:
    now = timezone.now()
    return Coupon.objects.create(
        code="TEN",
        discount_type=Coupon.TYPE_PERCENTAGE,
        value=Decimal("10.00"),
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=1),
        **kwargs,
    )


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        ([(1100, 1)], 1100),
        ([(1100, 5)], 5500),
        ([(1100, 2), (300, 1)], 2500),
        ([(300, 1)], 300),
        ([(None, 3)], 1000),  # no weight in the catalogue: the default parcel of 1 kg
        ([(300, 1), (None, 1)], 1000),
        ([(11000, 1), (None, 1)], 11000),  # never less than what is known
    ],
)
def test_the_courier_is_asked_for_the_weight_of_the_cart(
    monkeypatch: pytest.MonkeyPatch, lines: list[tuple[int | None, int]], expected: int
) -> None:
    asked: list[int] = []
    real = FakeShippingProvider.get_rates

    def spy(self: FakeShippingProvider, pin_code: str, weight_grams: int) -> Any:
        asked.append(weight_grams)
        return real(self, pin_code, weight_grams)

    monkeypatch.setattr(FakeShippingProvider, "get_rates", spy)
    cart = [(_variant(f"p{n}", weight=w), q) for n, (w, q) in enumerate(lines)]
    assert _session(APIClient(), cart).status_code == 201
    assert asked == [expected]


def test_a_heavy_cart_pays_the_heavy_price_up_to_the_order() -> None:
    client = APIClient()
    res = _session(client, [(_variant("pack", weight=11000), 1)])
    assert res.status_code == 201
    assert res.json()["shipping_inr"] == "199.00"

    token = res.json()["session_token"]
    done = client.post(f"/api/v1/checkout/sessions/{token}/confirm/", {}, format="json")
    assert done.status_code in (200, 201), done.json()
    assert Order.objects.get().shipping_inr == Decimal("199.00")


@pytest.mark.parametrize(
    "exclusion",
    [
        {"excluded_category_slugs": ["pla"]},
        {"excluded_category_slugs": ["filaments"]},  # the main category covers its subcategories
        {"excluded_brand_slugs": ["esun"]},
    ],
)
def test_an_excluded_line_gets_no_discount(exclusion: dict[str, list[str]]) -> None:
    coupon = _coupon(**exclusion)
    excluded = _variant("out", brand="esun", category="pla", parent="filaments")
    included = _variant("in", brand="bambu", category="nozzles", parent="spares")
    client = APIClient()
    res = _session(client, [(excluded, 1), (included, 1)], "TEN")
    assert res.status_code == 201, res.json()
    assert res.json()["discount_inr"] == "100.00"  # 10% of one line, not of both

    token = res.json()["session_token"]
    done = client.post(f"/api/v1/checkout/sessions/{token}/confirm/", {}, format="json")
    assert done.status_code in (200, 201), done.json()
    assert CouponRedemption.objects.get(coupon=coupon).discount_inr == Decimal("100.00")


def test_a_coupon_is_refused_when_everything_is_excluded() -> None:
    _coupon(excluded_category_slugs=["filaments"])
    variant = _variant("out", category="pla", parent="filaments")
    res = _session(APIClient(), [(variant, 1)], "TEN")
    assert res.status_code == 400
    assert "No eligible items" in str(res.json())
