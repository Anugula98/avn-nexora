"""Razorpay sandbox (test mode): real HTTP calls to api.razorpay.com.

Opt-in: runs only when RAZORPAY_SANDBOX_KEY_ID and RAZORPAY_SANDBOX_KEY_SECRET are set (test-mode
keys, rzp_test_...). The test and CI settings remove the ordinary RAZORPAY_* variables so that
normal runs never call Razorpay. Live-mode keys are refused here.

Covers what is possible without a customer completing checkout: authentication, order creation
with the amount in paise, reading the order back, and how unknown payments are reported.
Capturing and refunding a payment needs the hosted checkout (LAUNCH_GATE L-01, L-02).
"""

from __future__ import annotations

import json
import os
import urllib.error

import pytest

from integrations.payment import RazorpayPaymentProvider

KEY_ID = os.environ.get("RAZORPAY_SANDBOX_KEY_ID", "")
KEY_SECRET = os.environ.get("RAZORPAY_SANDBOX_KEY_SECRET", "")

pytestmark = pytest.mark.skipif(
    not (KEY_ID and KEY_SECRET),
    reason="Razorpay sandbox keys not set (RAZORPAY_SANDBOX_KEY_ID / RAZORPAY_SANDBOX_KEY_SECRET).",
)


def provider() -> RazorpayPaymentProvider:
    assert KEY_ID.startswith("rzp_test_"), "sandbox tests only run with test-mode keys"
    return RazorpayPaymentProvider(KEY_ID, KEY_SECRET)


def test_order_is_created_and_reads_back():
    prov = provider()
    order = prov.create_order(amount_paise=12345, currency="INR", receipt="AVN-SANDBOX-F4")
    assert order.provider_order_id.startswith("order_")
    assert (order.amount_paise, order.currency, order.receipt) == (12345, "INR", "AVN-SANDBOX-F4")
    fetched = prov._request("GET", f"/orders/{order.provider_order_id}")
    assert fetched["status"] == "created"
    assert fetched["amount"] == 12345 and fetched["amount_paid"] == 0


def test_wrong_secret_is_rejected():
    bad = RazorpayPaymentProvider(KEY_ID, "not-the-secret")
    with pytest.raises(urllib.error.HTTPError) as exc:
        bad.create_order(amount_paise=100, currency="INR", receipt="AVN-SANDBOX-BAD")
    assert exc.value.code == 401


def test_unknown_payment_is_an_error_not_a_success():
    with pytest.raises(urllib.error.HTTPError) as exc:
        provider().fetch_payment("pay_doesnotexist000")
    assert exc.value.code in (400, 404)
    body = json.loads(exc.value.read().decode())
    assert body["error"]["code"] == "BAD_REQUEST_ERROR"
