"""A customer who leaves before paying finds the order on the cart page and can change it."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import ProductVariant
from checkout.tests.test_checkout import _setup_checkout_cart
from inventory.models import InventoryLevel
from orders.models import Order
from orders.services import cancel_order, transition
from payments.models import Payment
from payments.services import mark_payment_captured
from promotions.models import Coupon

pytestmark = [pytest.mark.django_db, pytest.mark.exact_money]
ADDRESS = {
    "recipient_name": "Riya Sharma",
    "phone": "9876543210",
    "line1": "42 Indiranagar",
    "line2": "",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pin_code": "560038",
}
UNPAID, BACK = "/api/v1/orders/unpaid/", "/api/v1/orders/unpaid/back-to-cart/"


def place(client: APIClient, coupon: str = "") -> tuple[Order, ProductVariant]:
    variant = _setup_checkout_cart(client, qty=2)
    data = {"customer_email": "riya@example.com", "coupon_code": coupon, "address": ADDRESS}
    session = client.post("/api/v1/checkout/sessions/", data, format="json").json()
    url = f"/api/v1/checkout/sessions/{session['session_token']}/confirm/"
    answer = client.post(url, {}, format="json")
    assert answer.status_code == 200, answer.json()
    return Order.objects.get(order_number=answer.json()["order"]["order_number"]), variant


def test_a_guest_finds_the_order_and_takes_it_back_to_the_cart() -> None:
    client = APIClient()
    assert client.get(UNPAID).json() == {"order": None}
    order, variant = place(client)
    level = InventoryLevel.objects.get(variant_id=variant.pk)
    before = level.quantity_on_hand
    assert client.get("/api/v1/cart/").json()["items"] == []
    found = client.get(UNPAID)
    assert found.json()["order"]["order_number"] == order.order_number
    assert found.json()["order"]["can_pay_online"] is True
    assert "no-store" in found["Cache-Control"]

    # Nobody else sees or changes it, also not with the number.
    other = APIClient()
    assert other.get(UNPAID).json() == {"order": None}
    number = {"order_number": order.order_number}
    assert other.post(BACK, number, format="json").status_code == 409
    order.refresh_from_db()
    assert order.status == Order.STATUS_PENDING_PAYMENT

    answer = client.post(BACK, number, format="json")
    assert answer.status_code == 200 and answer.json()["missed"] == []
    assert [i["quantity"] for i in answer.json()["cart"]["items"]] == [2]
    order.refresh_from_db()
    level.refresh_from_db()
    assert order.status == Order.STATUS_CANCELLED
    assert level.quantity_on_hand == before + 2
    assert client.get(UNPAID).json() == {"order": None}
    assert client.post(BACK, number, format="json").status_code == 409  # twice does nothing
    assert client.get("/api/v1/cart/").json()["items"][0]["quantity"] == 2


def test_a_paid_order_is_never_cancelled() -> None:
    client = APIClient()
    order, _ = place(client)
    with patch("orders.views._unpaid_order", return_value=order):  # paid just after it was read
        payment = Payment.objects.get(order_id=order.pk)
        mark_payment_captured(
            provider_order_id=payment.provider_order_id, provider_payment_id="pay_1"
        )
        answer = client.post(BACK, {"order_number": order.order_number}, format="json")
    assert answer.status_code == 409
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert client.get("/api/v1/cart/").json()["items"] == []
    assert client.get(UNPAID).json() == {"order": None}


def test_a_signed_in_customer_sees_only_the_own_order() -> None:
    client = APIClient()
    client.force_login(User.objects.create_user(email="riya@example.com", password="x-Long-pass-1"))
    order, _ = place(client)
    again = APIClient()  # another device
    again.force_login(User.objects.get(email="riya@example.com"))
    assert again.get(UNPAID).json()["order"]["order_number"] == order.order_number
    stranger = APIClient()
    stranger.force_login(User.objects.create_user(email="s@example.com", password="x-Long-pass-1"))
    assert stranger.get(UNPAID).json() == {"order": None}


def test_what_is_no_longer_sold_is_named() -> None:
    client = APIClient()
    order, variant = place(client)
    ProductVariant.objects.filter(pk=variant.pk).update(is_active=False)
    answer = client.post(BACK, {"order_number": order.order_number}, format="json").json()
    assert answer["missed"] == ["Chk Filament"] and answer["cart"]["items"] == []


def test_the_coupon_can_be_used_again_only_if_the_order_was_not_paid() -> None:
    now = timezone.now()
    coupon = Coupon.objects.create(
        code="ONCE",
        discount_type=Coupon.TYPE_FIXED,
        value=Decimal("100.00"),
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=1),
    )
    order, _ = place(APIClient(), "ONCE")
    coupon.refresh_from_db()
    assert coupon.times_redeemed == 1
    cancel_order(order.pk)
    coupon.refresh_from_db()
    assert coupon.times_redeemed == 0


def test_a_paid_order_keeps_its_coupon_used() -> None:
    now = timezone.now()
    coupon = Coupon.objects.create(
        code="ONCE",
        discount_type=Coupon.TYPE_FIXED,
        value=Decimal("100.00"),
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=1),
    )
    order, _ = place(APIClient(), "ONCE")
    transition(order.pk, Order.STATUS_PAID)
    cancel_order(order.pk)
    coupon.refresh_from_db()
    assert coupon.times_redeemed == 1
