"""RazorpayPaymentProvider against a fake HTTP layer (F4 integration status).

Checks the parts that can be checked without Razorpay: the documented signature scheme
(HMAC-SHA256 of "order_id|payment_id" with the key secret; webhooks: HMAC-SHA256 of the raw
body with the webhook secret) and the requests sent for orders, refunds and payment lookups.
A live test-mode call is payments/tests/test_payments.py::test_razorpay_test_mode_order_creation,
skipped unless RAZORPAY_KEY_ID/SECRET are set.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from unittest import mock

from integrations.payment import ProviderRefund, RazorpayPaymentProvider

KEY_ID, KEY_SECRET, WEBHOOK_SECRET = "rzp_test_contract", "contract-secret", "webhook-secret"


def provider() -> RazorpayPaymentProvider:
    return RazorpayPaymentProvider(KEY_ID, KEY_SECRET, webhook_secret=WEBHOOK_SECRET)


def sign(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def test_checkout_signature_matches_razorpays_scheme():
    good = sign(KEY_SECRET, b"order_ABC|pay_XYZ")
    assert provider().verify_payment("order_ABC", "pay_XYZ", good)
    assert not provider().verify_payment("order_ABC", "pay_OTHER", good)
    assert not provider().verify_payment(
        "order_ABC", "pay_XYZ", sign("wrong", b"order_ABC|pay_XYZ")
    )


def test_webhook_signature_uses_the_webhook_secret_over_the_raw_body():
    body = b'{"event":"payment.captured"}'
    assert provider().verify_webhook(body, sign(WEBHOOK_SECRET, body))
    assert not provider().verify_webhook(body, sign(KEY_SECRET, body))
    assert not provider().verify_webhook(body + b" ", sign(WEBHOOK_SECRET, body))


def test_without_a_webhook_secret_every_message_is_refused():
    body = b'{"event":"payment.captured"}'
    unset = RazorpayPaymentProvider(KEY_ID, KEY_SECRET)
    assert not unset.verify_webhook(body, sign(KEY_SECRET, body))
    assert not unset.verify_webhook(body, sign("", body))


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def read(self) -> bytes:
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        return None


def _capture(payload: dict):
    calls = []

    def fake_urlopen(req, timeout):
        calls.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "timeout": timeout,
                "auth": req.get_header("Authorization"),
                "body": json.loads(req.data) if req.data else None,
            }
        )
        return FakeResponse(payload)

    return calls, mock.patch("integrations.payment.urllib.request.urlopen", fake_urlopen)


def test_order_creation_request():
    calls, patch = _capture(
        {"id": "order_1", "amount": 150000, "currency": "INR", "receipt": "AVN-1"}
    )
    with patch:
        order = provider().create_order(150000, "INR", "AVN-1")
    assert order.provider_order_id == "order_1" and order.amount_paise == 150000
    (call,) = calls
    assert call["method"] == "POST" and call["url"] == "https://api.razorpay.com/v1/orders"
    assert call["body"] == {"amount": 150000, "currency": "INR", "receipt": "AVN-1"}
    assert call["auth"] == "Basic " + base64.b64encode(f"{KEY_ID}:{KEY_SECRET}".encode()).decode()
    assert call["timeout"] == 10


def test_refund_request():
    calls, patch = _capture({"id": "rfnd_1"})
    with patch:
        # refund() now returns id and status (L-29); Razorpay omitted status here -> pending
        result = provider().refund("pay_9", 5000, idempotency_key="return:1:partial_refund")
    assert result == ProviderRefund("rfnd_1", status="pending")
    assert calls[0]["url"] == "https://api.razorpay.com/v1/payments/pay_9/refund"
    assert calls[0]["method"] == "POST" and calls[0]["body"] == {"amount": 5000}


def test_payment_lookup_request():
    calls, patch = _capture(
        {
            "id": "pay_9",
            "status": "captured",
            "amount": 5000,
            "order_id": "order_1",
            "currency": "INR",
        }
    )
    with patch:
        status = provider().fetch_payment("pay_9")
    assert calls[0]["method"] == "GET" and calls[0]["url"].endswith("/payments/pay_9")
    assert (status.status, status.amount_paise, status.provider_order_id) == (
        "captured",
        5000,
        "order_1",
    )
