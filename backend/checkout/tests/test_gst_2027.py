"""GST on delivery (PROD-033), and the made-up GSTIN that may never meet real money."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.auth.models import AnonymousUser
from rest_framework.test import APIClient

from cart.tests.test_delivery_estimate import ADDRESS, _variant
from checkout.models import Seller, gstin_check_digit_ok, is_sample_gstin
from checkout.sellers import get_default_seller
from checkout.tax import TaxLineInput, calculate_gst_for_lines, delivery_by_rate
from common.ordering import ordering_paused
from shipping.models import DeliverySettings

D = Decimal
SAMPLE = "29XXXXX0000X1Z4"


@pytest.mark.parametrize(
    ("shipping", "goods", "parts"),
    [
        ("99.00", [("599.00", "18")], {"18": "99.00"}),
        ("0.00", [("599.00", "18")], {}),
        ("99.00", [("100.00", "18"), ("100.00", "5")], {"5": "49.50", "18": "49.50"}),
        ("100.00", [("1.00", "18"), ("1.00", "12"), ("1.00", "5")], None),
        ("99.00", [("0.00", "5"), ("0.00", "18")], {"18": "99.00"}),
    ],
)
def test_delivery_has_the_rates_of_the_goods(shipping, goods, parts) -> None:
    found = delivery_by_rate(D(shipping), [(D(value), D(rate)) for value, rate in goods])
    assert sum(found.values(), D(0)) == D(shipping)
    if parts is not None:
        assert found == {D(rate): D(part) for rate, part in parts.items()}


@pytest.mark.django_db
def test_one_spool_with_delivery() -> None:
    line = TaxLineInput(1, D("599.00"), D("0.00"), D("18"))
    here = calculate_gst_for_lines(
        lines=[line], seller_state="29", buyer_state="Karnataka", shipping_inr=D("99.00")
    )
    assert (here.cgst_inr, here.sgst_inr, here.igst_inr) == (D("62.82"), D("62.82"), D("0.00"))
    there = calculate_gst_for_lines(
        lines=[line], seller_state="29", buyer_state="Kerala", shipping_inr=D("99.00")
    )
    assert (there.igst_inr, there.total_tax_inr) == (D("125.64"), D("125.64"))


def test_which_gstin_is_made_up() -> None:
    assert gstin_check_digit_ok(SAMPLE)
    assert is_sample_gstin(SAMPLE) and is_sample_gstin("29ABCDE1234F1ZW")
    assert not is_sample_gstin("27AABCU9603R1ZM") and not is_sample_gstin("")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("gstin", "key", "paused"),
    [
        (SAMPLE, "rzp_live_x", True),
        (SAMPLE, "rzp_test_x", False),
        ("27AABCU9603R1ZM", "rzp_live_x", False),
        ("", "rzp_live_x", False),
    ],
)
def test_a_made_up_gstin_never_takes_real_money(monkeypatch, gstin, key, paused) -> None:
    get_default_seller()
    Seller.objects.update(gstin=gstin)
    monkeypatch.setenv("RAZORPAY_KEY_ID", key)
    assert ordering_paused(AnonymousUser()) is paused


@pytest.mark.django_db
@pytest.mark.parametrize(("free_from", "shipping"), [("1180.00", "0.00"), ("1180.01", "99.00")])
def test_free_delivery_counts_the_price_that_customers_see(free_from, shipping) -> None:
    get_default_seller()
    Seller.objects.update(gstin=SAMPLE)
    DeliverySettings.objects.create(free_from_inr=free_from)
    client = APIClient()
    item = {"variant_id": _variant("gst-free", 400).pk, "quantity": 2}  # 2 x 500 before GST
    client.post("/api/v1/cart/items/", item, format="json")
    body = {"customer_email": "a@demo.invalid", "address": ADDRESS}
    session = client.post("/api/v1/checkout/sessions/", body, format="json").json()
    assert session["shipping_inr"] == shipping
