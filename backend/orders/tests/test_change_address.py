"""The customer can send an order somewhere else until it is packed."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from audit.models import AuditLog
from common.testing import make_order
from orders.models import Order, OrderAddress, OrderNote
from shipping.models import DeliveryArea, Shipment

pytestmark = pytest.mark.django_db
OLD = {
    "recipient_name": "Asha", "phone": "9876543210", "line1": "1 Old Street", "line2": "",
    "city": "Bengaluru", "state": "Karnataka", "pin_code": "560001",
}
NEW = {**OLD, "line1": "2 New Street", "city": "Pune", "state": "maharashtra", "pin_code": "411018"}


@pytest.fixture
def buyer() -> User:
    return User.objects.create_user(email="buyer@demo.invalid", password="x-Pass-2026")


@pytest.fixture
def order(buyer: User) -> Order:
    order = make_order(
        "500.00", user_id=buyer.pk, customer_email=buyer.email, status=Order.STATUS_PAID
    )
    OrderAddress.objects.create(order=order, **OLD)
    return order


def put(order: Order, user: User, body: dict = NEW):
    client = APIClient()
    client.force_authenticate(user)
    return client.put(f"/api/v1/orders/{order.order_number}/address/", body, format="json")


def test_the_order_goes_to_the_new_address(order: Order, buyer: User) -> None:
    answer = put(order, buyer)
    assert answer.status_code == 200, answer.json()
    assert answer.json()["shipping_address"] == {**NEW, "state": "Maharashtra"}
    assert answer.json()["can_change_address"] is True
    order.refresh_from_db()
    assert order.total_inr == Decimal("500.00")  # the price stays
    assert order.expected_delivery_date == timezone.localdate() + timedelta(days=5)
    assert "1 Old Street" in OrderNote.objects.get(order=order).body  # staff see it
    assert AuditLog.objects.filter(action="update_order_details", actor=buyer).exists()


def test_a_correction_in_the_same_place_keeps_the_day(order: Order, buyer: User) -> None:
    assert put(order, buyer, {**OLD, "line1": "1A Old Street"}).status_code == 200
    order.refresh_from_db()
    assert order.expected_delivery_date is None


@pytest.mark.parametrize("status", ["processing", "shipped", "delivered", "cancelled"])
def test_not_after_packing(order: Order, buyer: User, status: str) -> None:
    Order.objects.filter(pk=order.pk).update(status=status)
    answer = put(order, buyer)
    assert answer.status_code == 400 and "contact us" in answer.json()["detail"]
    order.shipping_address.refresh_from_db()
    assert order.shipping_address.line1 == "1 Old Street"


def test_not_once_the_courier_has_the_parcel_booked(order: Order, buyer: User) -> None:
    Shipment.objects.create(order=order)
    assert put(order, buyer).status_code == 400


def test_not_where_we_do_not_deliver_and_not_half_an_address(order: Order, buyer: User) -> None:
    DeliveryArea.objects.create(pin_prefix="560")
    assert "do not deliver" in put(order, buyer).json()["detail"]
    assert put(order, buyer, {**OLD, "pin_code": "0"}).status_code == 400
    assert put(order, buyer, {"line1": "only this"}).status_code == 400
    order.shipping_address.refresh_from_db()
    assert order.shipping_address.pin_code == "560001"


def test_not_to_another_state_once_gst_was_charged(order: Order, buyer: User) -> None:
    Order.objects.filter(pk=order.pk).update(
        tax_inr=Decimal("90.00"), total_inr=Decimal("590.00")
    )
    assert "state" in put(order, buyer).json()["detail"]
    assert put(order, buyer, {**OLD, "line1": "9 Old Street"}).status_code == 200


def test_only_the_customer_who_ordered(order: Order) -> None:
    other = User.objects.create_user(email="other@demo.invalid", password="x-Pass-2026")
    assert put(order, other).status_code == 404
    url = f"/api/v1/orders/{order.order_number}/address/?email={order.customer_email}"
    assert APIClient().put(url, NEW, format="json").status_code in (401, 403)
