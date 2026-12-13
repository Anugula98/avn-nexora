"""Refund status follows Razorpay (L-29, found in the local Razorpay run on 2026-12-11).

Refunds were stored as "processed" as soon as Razorpay accepted them, although Razorpay reported
them "pending", and refund.processed / refund.failed webhooks were ignored. A refund that later
failed at Razorpay still looked paid out, and still counted against the refund cap.
"""

import hashlib
import hmac
import json
import uuid
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from integrations.payment import FakePaymentProvider, ProviderRefund
from payments.models import Payment, PaymentEvent, ReconciliationMismatch, Refund
from payments.services import issue_refund, process_payment_event, reconcile_payments
from returns.tests.test_returns import _setup_delivered_order

pytestmark = pytest.mark.django_db


class PendingProvider(FakePaymentProvider):
    """Like Razorpay: refunds start pending; fetch_refund reports what `remote` says."""

    def __init__(self, remote: str = "pending") -> None:
        super().__init__()
        self.remote = remote

    def refund(
        self, provider_payment_id: str, amount_paise: int, *, idempotency_key: str
    ) -> ProviderRefund:
        return ProviderRefund(f"rfnd_test_{uuid.uuid4().hex[:10]}", status="pending")

    def fetch_refund(self, provider_refund_id: str) -> ProviderRefund:
        return ProviderRefund(provider_refund_id=provider_refund_id, status=self.remote)


@pytest.fixture
def paid_order(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    order, _, _ = _setup_delivered_order("printer")  # total 1180.00, paid via fake provider
    return order


def refund(order, amount, key, provider=None):
    return issue_refund(
        order_id=order.pk,
        amount_inr=Decimal(amount),
        idempotency_key=key,
        provider=provider or PendingProvider(),
    )


def webhook(event: str, provider_refund_id: str, payment_id: str = "pay_ret_1"):
    body = json.dumps(
        {
            "event": event,
            "event_id": f"evt_{event}_{provider_refund_id}",
            "payload": {
                "refund": {
                    "entity": {
                        "id": provider_refund_id,
                        "payment_id": payment_id,
                        "status": event.split(".")[1],
                    }
                },
                "payment": {"entity": {"id": payment_id}},
            },
        }
    ).encode()
    sig = hmac.new(FakePaymentProvider().secret.encode(), body, hashlib.sha256).hexdigest()
    return APIClient().post(
        "/api/v1/payments/webhook/",
        data=body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=sig,
    )


def test_refund_is_pending_until_razorpay_confirms(paid_order):
    r = refund(paid_order, "500.00", "k1")
    assert r.status == Refund.STATUS_PENDING


def test_refund_processed_webhook_marks_it_processed(paid_order):
    r = refund(paid_order, "500.00", "k1")
    assert webhook("refund.processed", r.provider_refund_id).status_code == 200
    r.refresh_from_db()
    assert r.status == Refund.STATUS_PROCESSED
    assert PaymentEvent.objects.get(event_type="refund.processed").provider_refund_id == (
        r.provider_refund_id
    )


def test_refund_failed_webhook_restores_payment_and_flags_finance(paid_order):
    r = refund(paid_order, "1180.00", "k1")
    payment = Payment.objects.get(order=paid_order)
    assert payment.status == Payment.STATUS_REFUNDED

    assert webhook("refund.failed", r.provider_refund_id).status_code == 200
    r.refresh_from_db()
    payment.refresh_from_db()
    assert r.status == Refund.STATUS_FAILED
    assert payment.status == Payment.STATUS_CAPTURED  # nothing actually refunded
    flag = ReconciliationMismatch.objects.get(payment=payment)
    assert flag.provider_status == "refund_failed" and flag.local_amount_paise == 118000


def test_failed_refund_does_not_count_against_the_cap(paid_order):
    first = refund(paid_order, "1180.00", "k1")
    webhook("refund.failed", first.provider_refund_id)
    again = refund(paid_order, "1180.00", "k2")  # the database trigger must allow this too
    assert again.status == Refund.STATUS_PENDING
    assert Payment.objects.get(order=paid_order).status == Payment.STATUS_REFUNDED


def test_webhook_before_refund_row_is_retried_not_dropped(paid_order):
    webhook("refund.processed", "rfnd_not_yet_saved")
    event = PaymentEvent.objects.get(provider_refund_id="rfnd_not_yet_saved")
    assert event.processed is False  # kept for the retry / reconciliation run


def test_reconciliation_settles_pending_refunds_without_webhooks(paid_order):
    done = refund(paid_order, "100.00", "k1")
    assert reconcile_payments(provider=PendingProvider(remote="processed")) == 0
    done.refresh_from_db()
    assert done.status == Refund.STATUS_PROCESSED

    failed = refund(paid_order, "200.00", "k2")
    reconcile_payments(provider=PendingProvider(remote="failed"))
    failed.refresh_from_db()
    assert failed.status == Refund.STATUS_FAILED


def test_duplicate_processed_webhook_is_harmless(paid_order):
    r = refund(paid_order, "500.00", "k1")
    webhook("refund.processed", r.provider_refund_id)
    webhook("refund.processed", r.provider_refund_id)
    r.refresh_from_db()
    assert r.status == Refund.STATUS_PROCESSED
    assert not process_payment_event(PaymentEvent.objects.get().pk)  # already processed
