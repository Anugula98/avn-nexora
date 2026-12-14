"""The same webhook, any number of times, changes order, payment and refund exactly once (PF1).

``record_webhook_event`` caught IntegrityError without a savepoint, so a duplicate inside a
transaction broke that whole transaction on PostgreSQL. Every case runs with a transaction per
request and without one (how production runs).
"""

import hashlib
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest import mock

import pytest
from django.db import connections, transaction
from rest_framework.test import APIClient

from common.testing import make_order
from common.testing_modes import MODES, set_transaction_mode
from integrations.payment import FakePaymentProvider
from invoices.models import Invoice, InvoiceCounter
from orders.models import Order, OrderStatusHistory
from orders.tests.test_staff_admin import _paid_order
from payments.models import Payment, PaymentEvent, ReconciliationMismatch, Refund
from payments.services import initiate_payment, issue_refund, record_webhook_event
from payments.tasks import process_payment_event_task
from returns.tests.test_returns import _setup_delivered_order

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def _media(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture(params=MODES)
def mode(request, monkeypatch):
    set_transaction_mode(monkeypatch, request.param)
    return request.param


def _post(event: str, *, order_id: str = "", payment_id: str = "", refund_id: str = "") -> int:
    payload: dict = {"payment": {"entity": {"id": payment_id, "order_id": order_id}}}
    if refund_id:
        payload["refund"] = {"entity": {"id": refund_id, "payment_id": payment_id}}
    body = json.dumps({"event": event, "event_id": f"evt_{event}", "payload": payload}).encode()
    signature = hmac.new(FakePaymentProvider().secret.encode(), body, hashlib.sha256).hexdigest()
    res = APIClient(raise_request_exception=False).post(
        "/api/v1/payments/webhook/",
        data=body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=signature,
    )
    return res.status_code


def _send(times: int, how: str, event: str, **ids: str) -> list[int]:
    if how == "one after another":
        return [_post(event, **ids) for _ in range(times)]

    def in_thread(_: int) -> int:
        try:
            return _post(event, **ids)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=times) as pool:
        return list(pool.map(in_thread, range(times)))


repeated = pytest.mark.parametrize(
    ("times", "how"),
    [
        (1, "one after another"),
        (2, "one after another"),
        (5, "one after another"),
        (2, "at once"),
        (5, "at once"),
    ],
)


def _unpaid_copy_of_a_real_order() -> tuple[Order, Payment]:
    """An order with lines and address (so it can be invoiced) that still awaits payment."""
    order = _paid_order()
    Payment.objects.filter(order=order).delete()
    OrderStatusHistory.objects.filter(order=order).delete()
    # Queryset.delete is blocked on invoices: use the raw table for this test setup only.
    with connections["default"].cursor() as cursor:
        cursor.execute("DELETE FROM invoices_invoice WHERE order_id = %s", [order.pk])
        cursor.execute("DELETE FROM invoices_invoicecounter")
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_PENDING_PAYMENT)
    order.refresh_from_db()
    return order, initiate_payment(order=order)


@repeated
def test_captured_webhook_pays_the_order_once(mode, times, how) -> None:
    order, payment = _unpaid_copy_of_a_real_order()
    statuses = _send(
        times, how, "payment.captured", order_id=payment.provider_order_id, payment_id="pay_dup"
    )
    assert statuses == [200] * times

    order.refresh_from_db()
    payment.refresh_from_db()
    assert (order.status, payment.status) == (Order.STATUS_PAID, Payment.STATUS_CAPTURED)
    assert OrderStatusHistory.objects.filter(order=order, to_status="paid").count() == 1
    assert Invoice.objects.filter(order=order).count() == 1
    assert InvoiceCounter.objects.get(doc_type="invoice").last_number == 1
    assert PaymentEvent.objects.get().processed is True


@repeated
@pytest.mark.parametrize("outcome", ["processed", "failed"])
def test_refund_webhook_settles_the_refund_once(mode, times, how, outcome) -> None:
    order, _, _ = _setup_delivered_order("printer")
    refund = issue_refund(order_id=order.pk, amount_inr=Decimal("1180.00"), idempotency_key="k")
    Refund.objects.filter(pk=refund.pk).update(status=Refund.STATUS_PENDING)
    statuses = _send(
        times,
        how,
        f"refund.{outcome}",
        payment_id="pay_ret_1",
        refund_id=refund.provider_refund_id,
    )
    assert statuses == [200] * times

    assert Refund.objects.get().status == outcome
    assert Payment.objects.get(order=order).status == (
        Payment.STATUS_REFUNDED if outcome == "processed" else Payment.STATUS_CAPTURED
    )
    flags = ReconciliationMismatch.objects.filter(provider_status="refund_failed").count()
    assert flags == (1 if outcome == "failed" else 0)
    assert PaymentEvent.objects.get().processed is True


def test_duplicate_inside_a_transaction_leaves_it_usable() -> None:
    event = {"idempotency_key": "k", "event_type": "payment.failed", "provider_order_id": "o"}
    with transaction.atomic():
        first, created = record_webhook_event(**event)
        assert first is not None and created is True
        assert record_webhook_event(**event) == (None, False)
        assert PaymentEvent.objects.count() == 1  # raised TransactionManagementError before
    assert PaymentEvent.objects.count() == 1


def test_resent_webhook_is_processed_if_the_first_delivery_broke_off(mode) -> None:
    """Razorpay resends after an error. The event was stored, but must not be skipped."""
    order, payment = _unpaid_copy_of_a_real_order()
    ids = {"order_id": payment.provider_order_id, "payment_id": "pay_retry"}
    with mock.patch.object(process_payment_event_task, "delay", side_effect=OSError("no broker")):
        assert _post("payment.captured", **ids) == 500
    assert _post("payment.captured", **ids) == 200
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert PaymentEvent.objects.get().processed is True


def test_repeat_before_the_worker_ran_pays_once(mode, monkeypatch) -> None:
    """A repeat can arrive while the first copy still waits for the worker: both are queued."""
    queued: list[int] = []
    monkeypatch.setattr(process_payment_event_task, "delay", queued.append)
    order = make_order(status=Order.STATUS_PENDING_PAYMENT)
    payment = initiate_payment(order=order, provider=FakePaymentProvider())
    ids = {"order_id": payment.provider_order_id, "payment_id": "pay_busy_worker"}
    assert [_post("payment.captured", **ids) for _ in range(2)] == [200, 200]
    assert len(queued) == 2
    assert PaymentEvent.objects.count() == 1

    for event_id in queued:
        process_payment_event_task(event_id)
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert OrderStatusHistory.objects.filter(order=order, to_status="paid").count() == 1
