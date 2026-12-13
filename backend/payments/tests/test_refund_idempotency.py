"""A retried refund must not pay the customer twice (found 2026-12-13, staging refund test).

If Razorpay makes a refund but its answer is lost (read timeout, dropped connection, or our own
transaction rolling back), the app has no refund row. The retry used to reach Razorpay as a brand
new request and refund again, and the timeout itself escaped as an HTTP 500.

`RazorpayServer` stands in for Razorpay at the HTTP level, following its documented
`X-Refund-Idempotency` rules: same key and body never creates a second refund; same key with a
different body is rejected.
"""

import io
import json
import re
import urllib.error
from decimal import Decimal
from email.message import Message
from unittest import mock

import pytest
from django.core.exceptions import ValidationError
from django.db import transaction

from integrations.payment import RazorpayPaymentProvider
from payments.models import Payment, Refund
from payments.services import issue_refund
from returns.tests.test_returns import _setup_delivered_order

pytestmark = pytest.mark.django_db


class RazorpayServer:
    def __init__(self) -> None:
        self.refunds: list[dict] = []
        self.by_key: dict[str, tuple[bytes, dict]] = {}
        self.keys: list[str | None] = []
        self.lose_next_answer: Exception | None = None

    def _reject(self, code: int, description: str):
        body = json.dumps({"error": {"description": description}}).encode()
        raise urllib.error.HTTPError(
            "https://api.razorpay.com", code, "x", Message(), io.BytesIO(body)
        )

    def urlopen(self, req, timeout=None):
        key = req.get_header("X-refund-idempotency")  # urllib capitalises header names like this
        self.keys.append(key)
        if key is not None and not re.fullmatch(r"[A-Za-z0-9_-]{10,}", key):
            self._reject(400, "invalid idempotency key")
        if key in self.by_key:
            body, refund = self.by_key[key]
            if body != req.data:
                self._reject(
                    409, "Different request with the same idempotency key already processed."
                )
        else:
            amount = json.loads(req.data)["amount"]
            refund = {"id": f"rfnd_{len(self.refunds) + 1}", "amount": amount, "status": "pending"}
            self.refunds.append(refund)
            if key is not None:
                self.by_key[key] = (req.data, refund)
        if self.lose_next_answer is not None:
            lost, self.lose_next_answer = self.lose_next_answer, None
            raise lost
        return io.BytesIO(json.dumps(refund).encode())


@pytest.fixture
def server():
    srv = RazorpayServer()
    with mock.patch("urllib.request.urlopen", srv.urlopen):
        yield srv


@pytest.fixture
def order(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    return _setup_delivered_order("printer")[0]  # 1180.00 paid


def refund(order, amount="100.00", key="return:1:partial_refund"):
    return issue_refund(
        order_id=order.pk,
        amount_inr=Decimal(amount),
        idempotency_key=key,
        provider=RazorpayPaymentProvider("rzp_test_x", "secret"),
    )


@pytest.mark.parametrize(
    "lost",
    [
        TimeoutError("The read operation timed out"),
        ConnectionResetError("Connection reset by peer"),
        urllib.error.URLError("timed out"),
        urllib.error.HTTPError("https://x", 504, "Gateway Timeout", Message(), io.BytesIO(b"")),
    ],
    ids=["read-timeout", "reset", "urlerror", "504"],
)
def test_retry_after_lost_answer_does_not_refund_twice(server, order, lost) -> None:
    server.lose_next_answer = lost
    with pytest.raises(ValidationError, match="may have gone through"):
        refund(order)
    assert not Refund.objects.exists()

    saved = refund(order)
    assert len(server.refunds) == 1
    assert saved.provider_refund_id == "rfnd_1"
    assert Payment.objects.get(order=order).status == Payment.STATUS_PARTIALLY_REFUNDED


def test_retry_after_our_own_rollback_does_not_refund_twice(server, order) -> None:
    with pytest.raises(RuntimeError), transaction.atomic():
        refund(order)
        raise RuntimeError("a later step of the return failed")
    assert not Refund.objects.exists()
    refund(order)
    assert len(server.refunds) == 1


def test_retry_with_another_amount_is_rejected_not_refunded_again(server, order) -> None:
    server.lose_next_answer = TimeoutError("timed out")
    with pytest.raises(ValidationError):
        refund(order, "100.00")
    with pytest.raises(ValidationError, match="same idempotency key"):
        refund(order, "150.00")
    assert len(server.refunds) == 1


def test_separate_refunds_use_separate_keys(server, order) -> None:
    refund(order, key="return:1:partial_refund")
    refund(order, key="return:2:partial_refund")
    assert len(server.refunds) == 2
    assert len(set(server.keys)) == 2
