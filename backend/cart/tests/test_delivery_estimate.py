"""Delivery price before checkout (owner 2026-12-22): product page and cart."""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from catalog.models import Brand, Category, Product, ProductVariant
from common.flags import set_flag
from inventory.models import Warehouse
from inventory.services import adjust_stock
from shipping.models import DeliverySettings

pytestmark = pytest.mark.django_db


def _variant(slug: str, weight: int | None) -> ProductVariant:
    brand, _ = Brand.objects.get_or_create(name="B", slug="b")
    cat, _ = Category.objects.get_or_create(name="C", slug="c")
    prod = Product.objects.create(
        name=slug,
        slug=slug,
        product_type="filament",
        brand=brand,
        category=cat,
        weight_grams=weight,
    )
    var = ProductVariant.objects.create(
        product=prod, sku=slug.upper(), title="1 kg", price_inr=Decimal("500.00")
    )
    wh, _ = Warehouse.objects.get_or_create(
        code="DEL-01",
        defaults={"name": "Delhi", "city": "Delhi", "state": "DL", "pin_code": "110001"},
    )
    adjust_stock(variant_id=var.pk, warehouse=wh, quantity_delta=20)
    return var


def _courier(name: str) -> None:
    set_flag("courier_delhivery", name == "delhivery")
    set_flag("courier_shiprocket", name == "shiprocket")


def test_the_product_page_shows_delhivery_price_for_its_weight(monkeypatch):
    monkeypatch.delenv("DELIVERY_PROVIDER", raising=False)
    _courier("delhivery")
    _variant("light", 400)
    _variant("unknown", None)
    client = APIClient()
    assert client.get("/api/v1/catalog/products/light/").json()["delivery_from_inr"] == "70.00"
    # No weight: counted as 1 kg, as at checkout.
    assert client.get("/api/v1/catalog/products/unknown/").json()["delivery_from_inr"] == "99.00"


def test_the_cart_shows_the_price_for_its_whole_weight(monkeypatch):
    monkeypatch.delenv("DELIVERY_PROVIDER", raising=False)
    _courier("delhivery")
    var = _variant("spool", 1200)
    client = APIClient()
    cart = client.post("/api/v1/cart/items/", {"variant_id": var.pk, "quantity": 4}, format="json")
    # 4.8 kg: 149 up to 3 kg, then 2 started kilograms at 40.
    assert cart.json()["delivery_from_inr"] == "229.00"


def test_no_estimate_when_another_courier_prices_at_checkout(monkeypatch):
    monkeypatch.delenv("DELIVERY_PROVIDER", raising=False)
    _courier("shiprocket")
    var = _variant("other", 400)
    client = APIClient()
    assert client.get("/api/v1/catalog/products/other/").json()["delivery_from_inr"] is None
    cart = client.post("/api/v1/cart/items/", {"variant_id": var.pk, "quantity": 1}, format="json")
    assert cart.json()["delivery_from_inr"] is None


ADDRESS = {
    "recipient_name": "Asha", "phone": "9876543210", "line1": "1 Test Street",
    "city": "Bengaluru", "state": "Karnataka", "pin_code": "560001",
}


@pytest.mark.parametrize(
    ("free_from", "shipping"), [(None, "99.00"), ("1000.01", "99.00"), ("1000.00", "0.00")]
)
def test_delivery_is_free_from_the_value_that_staff_set(free_from, shipping):
    DeliverySettings.objects.create(free_from_inr=free_from)
    var = _variant("free", 400)
    client = APIClient()
    cart = client.post("/api/v1/cart/items/", {"variant_id": var.pk, "quantity": 2}, format="json")
    assert cart.json()["free_delivery_from_inr"] == free_from
    body = {"customer_email": "a@demo.invalid", "address": ADDRESS}
    session = client.post("/api/v1/checkout/sessions/", body, format="json")
    assert session.status_code == 201, session.json()
    assert session.json()["shipping_inr"] == shipping


def test_without_a_setting_delivery_is_never_free():
    var = _variant("paid", 400)
    body = {"variant_id": var.pk, "quantity": 2}
    cart = APIClient().post("/api/v1/cart/items/", body, format="json")
    assert cart.json()["free_delivery_from_inr"] is None
