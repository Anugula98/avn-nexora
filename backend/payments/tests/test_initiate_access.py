"""Starting a payment requires proof of access to the order, whatever the payment provider.

The ownership check used to run only when REQUIRE_RAZORPAY was set. With the fake provider
(e2e, development, any staging that uses it) anyone who knew an order number could start a
payment on it and read back the amount (F4 permission matrix).
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from orders.models import Order

pytestmark = pytest.mark.django_db


def _order() -> Order:
    return Order.objects.create(
        customer_email="owner@example.com",
        subtotal_inr=Decimal("700.00"),
        total_inr=Decimal("700.00"),
    )


@pytest.mark.parametrize("require_razorpay", [False, True])
def test_a_stranger_cannot_start_a_payment(require_razorpay):
    order = _order()
    with override_settings(REQUIRE_RAZORPAY=require_razorpay):
        url = f"/api/v1/payments/orders/{order.order_number}/initiate/"
        res = APIClient().post(url, {}, format="json")
    assert res.status_code == 404
    assert "amount_inr" not in res.json()


@override_settings(REQUIRE_RAZORPAY=False)
def test_the_order_token_still_starts_a_payment_with_the_fake_provider():
    order = _order()
    res = APIClient().post(
        f"/api/v1/payments/orders/{order.order_number}/initiate/",
        {"token": order.lookup_token}, format="json",
    )
    assert res.status_code == 200
    assert res.json()["amount_inr"] == "700.00"
    assert res.json()["amount_paise"] == 70000
    # Without real keys there is no payment window to open.
    assert res.json()["checkout_key"] == ""
