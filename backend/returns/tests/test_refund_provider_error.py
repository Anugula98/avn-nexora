"""A refund Razorpay refuses must fail cleanly with Razorpay's reason (found 2026-12-11).

In a local Razorpay test-mode run, Razorpay answered the refund call with 400; the urllib
HTTPError escaped as an HTTP 500 with no message, and Razorpay's explanation was lost.
"""

import io
import json
import urllib.error
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from integrations.payment import FakePaymentProvider, ProviderRefund
from payments.models import Payment, Refund
from payments.services import issue_refund
from returns.tests.test_returns import _setup_delivered_order

pytestmark = pytest.mark.django_db

REASON = "Your account does not have enough balance to carry out the refund operation."


class RefusingProvider(FakePaymentProvider):
    def refund(
        self, provider_payment_id: str, amount_paise: int, *, idempotency_key: str
    ) -> ProviderRefund:
        body = json.dumps({"error": {"code": "BAD_REQUEST_ERROR", "description": REASON}})
        raise urllib.error.HTTPError(
            "https://api.razorpay.com/v1/payments/x/refund",
            400,
            "Bad Request",
            {},  # type: ignore[arg-type]
            io.BytesIO(body.encode()),
        )


def test_refused_refund_raises_validation_error_with_provider_reason(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    order, _, _ = _setup_delivered_order("printer")
    with pytest.raises(ValidationError, match="enough balance"):
        issue_refund(
            order_id=order.pk,
            amount_inr=Decimal("1180.00"),
            idempotency_key="refused-1",
            provider=RefusingProvider(),
        )
    assert not Refund.objects.exists()
    assert Payment.objects.get(order=order).status == Payment.STATUS_CAPTURED
