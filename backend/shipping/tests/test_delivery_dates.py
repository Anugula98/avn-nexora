"""The promised date counts the time to print and pack, in working days."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from cart.models import Cart
from cart.services import add_or_update_cart_item
from catalog.models import Brand, Category, Product, ProductVariant
from checkout.services import create_checkout_session
from integrations.shipping import FakeShippingProvider
from orders.models import Order, OrderLine
from shipping.services import days_until_sent, estimate_delivery_for_pin, order_lead_time_days

ADDRESS = {
    "recipient_name": "G",
    "phone": "9999999999",
    "line1": "MG Rd",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pin_code": "560001",
}


def _variant(sku: str, lead_time_days: int) -> ProductVariant:
    brand, _ = Brand.objects.get_or_create(name="AVN", slug="avn")
    category, _ = Category.objects.get_or_create(name="Decor", slug="decor")
    product = Product.objects.create(
        name=sku,
        slug=sku.lower(),
        product_type=Product.TYPE_PRINTED_PRODUCT,
        brand=brand,
        category=category,
        made_to_order=True,
        lead_time_days=lead_time_days,
        weight_grams=100,
    )
    return ProductVariant.objects.create(
        product=product, sku=sku, title="Red", price_inr=Decimal("449.00")
    )


@pytest.mark.parametrize(
    ("start", "business_days", "days"),
    [
        (date(2026, 12, 28), 0, 0),  # Monday
        (date(2026, 12, 28), 5, 5),  # to Saturday
        (date(2026, 12, 29), 5, 6),  # Tuesday to Monday, over one Sunday
        (date(2027, 1, 2), 1, 2),  # Saturday to Monday
        (date(2027, 1, 3), 1, 1),  # Sunday to Monday
        (date(2026, 12, 28), 12, 14),
        (date(2026, 12, 28), -3, 0),
    ],
)
def test_sundays_are_not_working_days(start: date, business_days: int, days: int) -> None:
    assert days_until_sent(business_days, start) == days


@pytest.mark.django_db
def test_the_pin_check_and_the_checkout_promise_the_same_date() -> None:
    cart = Cart.objects.create(session_key="dates")
    add_or_update_cart_item(cart=cart, variant_id=_variant("CLIP", 2).pk, quantity=1)
    add_or_update_cart_item(cart=cart, variant_id=_variant("VASE", 5).pk, quantity=1)
    courier = FakeShippingProvider()
    session = create_checkout_session(
        cart=cart,
        customer_email="a@example.com",
        address_data=ADDRESS,
        shipping_provider=courier,
    )
    page = estimate_delivery_for_pin("560001", lead_time_days=5, provider=courier)
    assert session.estimated_days == page["estimated_days"] == 3 + days_until_sent(5)
    assert page["expected_delivery_date"] == timezone.localdate() + timedelta(
        days=session.estimated_days
    )


@pytest.mark.django_db
def test_the_lead_time_of_an_order_ends_when_it_ships() -> None:
    order = Order.objects.create(
        customer_email="a@example.com",
        subtotal_inr=Decimal("449.00"),
        total_inr=Decimal("449.00"),
        status=Order.STATUS_PAID,
    )
    assert order_lead_time_days(order) == 0
    OrderLine.objects.create(
        order=order,
        variant=_variant("VASE", 5),
        sku="VASE",
        name="Vase",
        variant_title="Red",
        quantity=1,
        unit_price_inr=Decimal("449.00"),
        gst_rate=Decimal("0.00"),
        hsn_code="3926",
        line_total_inr=Decimal("449.00"),
    )
    assert order_lead_time_days(order) == 5
    order.status = Order.STATUS_SHIPPED
    assert order_lead_time_days(order) == 0
