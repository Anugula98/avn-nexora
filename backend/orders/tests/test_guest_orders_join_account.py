"""Guest orders join the account once its email is verified (owner 2026-12-22)."""

from decimal import Decimal

import pytest
from django.core import signing
from rest_framework.test import APIClient

from accounts.models import User
from accounts.services import EMAIL_VERIFY_SALT
from audit.models import AuditLog
from orders.models import Order

pytestmark = pytest.mark.django_db


def _order(email: str, user: User | None = None) -> Order:
    return Order.objects.create(
        customer_email=email,
        user=user,
        subtotal_inr=Decimal("100.00"),
        tax_inr=Decimal("0.00"),
        total_inr=Decimal("100.00"),
    )


def _verify(user: User):
    token = signing.dumps({"user_id": user.pk, "email": user.email}, salt=EMAIL_VERIFY_SALT)
    return APIClient().post("/api/v1/auth/verify-email/", {"token": token}, format="json")


def test_guest_orders_join_the_account_when_its_email_is_verified():
    other = User.objects.create_user(email="other@demo.invalid", is_email_verified=True)
    mine = [_order("Asha@Demo.invalid"), _order("asha@demo.invalid")]
    someone_elses = _order("someone@demo.invalid")
    already_owned = _order("asha@demo.invalid", user=other)
    asha = User.objects.create_user(email="asha@demo.invalid", is_email_verified=False)

    response = _verify(asha)

    assert response.status_code == 200
    assert response.json()["guest_orders_added"] == 2
    for order in mine:
        order.refresh_from_db()
        assert order.user_id == asha.pk
    someone_elses.refresh_from_db()
    already_owned.refresh_from_db()
    assert someone_elses.user_id is None
    assert already_owned.user_id == other.pk
    assert AuditLog.objects.filter(model_name="orders.Order", actor_email=asha.email).exists()


def test_an_unverified_account_gets_no_guest_orders():
    order = _order("ravi@demo.invalid")
    User.objects.create_user(email="ravi@demo.invalid", is_email_verified=False)
    order.refresh_from_db()
    assert order.user_id is None


def test_verifying_again_adds_nothing():
    asha = User.objects.create_user(email="asha@demo.invalid", is_email_verified=True)
    order = _order("asha@demo.invalid")
    assert _verify(asha).json()["guest_orders_added"] == 0
    order.refresh_from_db()
    assert order.user_id is None
