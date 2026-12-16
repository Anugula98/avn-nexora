"""Customers see what happened to their order or quote, not which member of staff did it."""

from __future__ import annotations

from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from orders.models import Order, OrderStatusHistory
from orders.services import transition
from quotations.models import QuoteRequest, QuoteStatusHistory

pytestmark = pytest.mark.django_db

STAFF = "staff-private@demo.invalid"


@pytest.fixture
def staff() -> User:
    return User.objects.create_user(
        email=STAFF, password="StrongPassword!2026", is_staff=True, is_email_verified=True
    )


@pytest.fixture
def buyer() -> User:
    return User.objects.create_user(
        email="buyer@demo.invalid", password="StrongPassword!2026", is_email_verified=True
    )


def test_an_order_does_not_name_the_staff_who_changed_it(buyer: User, staff: User) -> None:
    order = Order.objects.create(user=buyer, customer_email=buyer.email)
    transition(order.pk, Order.STATUS_PAID, actor=staff, reason="Checked by hand")
    assert OrderStatusHistory.objects.filter(actor_email=STAFF).exists()  # staff still see it

    owner, guest = APIClient(), APIClient()
    owner.force_authenticate(buyer)
    url = f"/api/v1/orders/{order.order_number}/"
    for answer in (
        owner.get("/api/v1/orders/"),
        owner.get(url),
        guest.get(f"{url}?token={order.lookup_token}"),
    ):
        assert answer.status_code == 200
        assert "Checked by hand" in answer.content.decode()
        assert STAFF not in answer.content.decode()


def test_a_quotation_does_not_name_the_staff_who_changed_it(buyer: User) -> None:
    quote = QuoteRequest.objects.create(
        customer=buyer,
        customer_email=buyer.email,
        configuration_id=uuid4(),
        model_file_id=uuid4(),
    )
    QuoteStatusHistory.objects.create(
        quote=quote, to_status="under_review", actor_email=STAFF, reason="Staff started review"
    )
    client = APIClient()
    client.force_authenticate(buyer)
    answer = client.get(f"/api/v1/quotations/{quote.pk}/")
    assert answer.status_code == 200
    assert "Staff started review" in answer.content.decode()
    assert STAFF not in answer.content.decode()
