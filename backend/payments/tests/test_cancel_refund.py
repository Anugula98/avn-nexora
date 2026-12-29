"""Cancelling a paid order must refund the customer (L-38, found 2026-12-13).

Cancelling only restored stock: the payment stayed captured, finance was not told, and staff had
no way to refund a cancelled order. Transactional tests, because the refund starts only once the
cancellation has committed.
"""

import io
import json
import urllib.error
from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ROLE_ORDER_MANAGER
from checkout.models import Seller
from integrations.payment import FakePaymentProvider
from inventory.models import InventoryLevel
from invoices.models import CreditNote, Invoice
from invoices.services import issue_invoice_for_order
from invoices.tasks import issue_invoice_for_order_task
from notifications.models import NotificationLog
from orders.models import Order
from orders.services import cancel_order
from orders.tests.test_staff_admin import _act, _paid_order, _staff
from payments.models import Payment, ReconciliationMismatch, Refund
from payments.services import (
    apply_refund_status,
    expire_unpaid_orders,
    initiate_payment,
    issue_refund,
    mark_payment_captured,
    process_payment_event,
    record_webhook_event,
)

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def _media(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path


def _refused():
    body = json.dumps({"error": {"description": "insufficient balance"}}).encode()
    return urllib.error.HTTPError("https://x", 400, "Bad Request", {}, io.BytesIO(body))


def _provider_down(error: Exception):
    return mock.patch.object(FakePaymentProvider, "refund", side_effect=error)


def _pending_order() -> Order:
    return Order.objects.create(
        customer_email="late@avnnexora.in",
        subtotal_inr=Decimal("500.00"),
        total_inr=Decimal("500.00"),
    )


def test_customer_cancelling_a_paid_order_is_refunded_in_full() -> None:
    order = _paid_order()
    user = User.objects.create_user(email="buyer@avnnexora.in", password="x-Buyer-Pass-1")
    Order.objects.filter(pk=order.pk).update(user_id=user.pk)
    issue_invoice_for_order(order_id=order.pk)
    client = APIClient()
    client.force_authenticate(user)

    for _ in range(2):  # a double click must not refund twice
        res = client.post(f"/api/v1/orders/{order.order_number}/cancel/")
        assert res.status_code == 200
        assert res.json()["status"] == "cancelled"

    refund = Refund.objects.get()
    assert refund.amount_inr == Decimal("1180.00")
    assert Payment.objects.get(order=order).status == Payment.STATUS_REFUNDED
    assert CreditNote.objects.get().amount_inr == Decimal("1180.00")
    assert not ReconciliationMismatch.objects.exists()


def test_the_customer_sees_the_refund_but_not_a_failed_one() -> None:
    order = _paid_order()
    url = f"/api/v1/orders/{order.order_number}/?token={order.lookup_token}"
    assert APIClient().get(url).json()["refunds"] == []

    cancel_order(order.pk)
    refund = Refund.objects.get()
    for status in (Refund.STATUS_PENDING, Refund.STATUS_PROCESSED):
        Refund.objects.filter(pk=refund.pk).update(status=status)
        [shown] = APIClient().get(url).json()["refunds"]
        assert set(shown) == {"amount_inr", "status", "created_at"}  # no payment ids or reasons
        assert (shown["amount_inr"], shown["status"]) == ("1180.00", status)

    Refund.objects.filter(pk=refund.pk).update(status=Refund.STATUS_FAILED)
    assert APIClient().get(url).json()["refunds"] == []


def _paid_order_without_invoice() -> Order:
    with mock.patch("payments.services.enqueue"):  # no worker: the invoice job never runs
        return _paid_order()


def test_refund_without_invoice_or_gst_sends_the_customer_a_receipt() -> None:
    """PROD-035: nothing to credit, so the customer gets a receipt and finance has no open point."""
    Seller.objects.update(gstin="")
    order = _paid_order_without_invoice()
    # The same total without GST: the database checks that the parts add up.
    Order.objects.filter(pk=order.pk).update(subtotal_inr=Decimal("1180.00"), tax_inr=0)
    cancel_order(order.pk)
    refund = Refund.objects.get()
    [receipt] = NotificationLog.objects.filter(subject__startswith="Refund receipt")
    assert receipt.recipient == order.customer_email
    for part in (order.order_number, "₹1180.00", refund.provider_refund_id, "not registered"):
        assert part in receipt.body
    assert not CreditNote.objects.exists()
    assert not ReconciliationMismatch.objects.exists()


def test_refund_without_invoice_tells_finance_when_gst_was_paid() -> None:
    order = _paid_order_without_invoice()
    assert not Invoice.objects.filter(order=order).exists()
    cancel_order(order.pk)
    assert Refund.objects.get().amount_inr == Decimal("1180.00")
    assert not CreditNote.objects.exists()
    flag = ReconciliationMismatch.objects.get(resolved=False)
    assert (flag.provider_status, flag.local_amount_paise) == ("credit_note_missing", 118000)


def test_late_invoice_job_skips_an_order_cancelled_in_the_meantime() -> None:
    order = _paid_order_without_invoice()
    cancel_order(order.pk)
    assert issue_invoice_for_order_task(order.pk) == ""
    assert not Invoice.objects.exists()


def test_cancelling_an_unpaid_order_refunds_nothing() -> None:
    order = _pending_order()
    initiate_payment(order=order)
    cancel_order(order.pk)
    assert not Refund.objects.exists()
    assert not ReconciliationMismatch.objects.exists()


@pytest.mark.parametrize("error", [_refused(), TimeoutError("timed out"), RuntimeError("bug")])
def test_failed_refund_still_cancels_and_flags_finance(error) -> None:
    order = _paid_order()
    with _provider_down(error):
        cancel_order(order.pk)
    order.refresh_from_db()
    assert order.status == Order.STATUS_CANCELLED
    assert not Refund.objects.exists()
    flag = ReconciliationMismatch.objects.get(resolved=False)
    assert (flag.provider_status, flag.local_amount_paise) == ("refund_due", 118000)


def test_payment_arriving_after_cancellation_is_refunded() -> None:
    order = _pending_order()
    payment = initiate_payment(order=order)
    cancel_order(order.pk)
    for _ in range(2):  # checkout page and webhook both report it
        mark_payment_captured(
            provider_order_id=payment.provider_order_id, provider_payment_id="pay_late"
        )
    order.refresh_from_db()
    assert order.status == Order.STATUS_CANCELLED
    assert Refund.objects.get().amount_inr == Decimal("500.00")


@pytest.mark.parametrize(
    ("refund_inr", "status"),
    [("1180.00", Payment.STATUS_REFUNDED), ("100.00", Payment.STATUS_PARTIALLY_REFUNDED)],
)
def test_late_captured_webhook_does_not_undo_a_refund(refund_inr: str, status: str) -> None:
    """Webhooks can be processed long after the refund, e.g. once a stopped worker restarts."""
    order = _paid_order()
    if status == Payment.STATUS_REFUNDED:
        cancel_order(order.pk)
    else:
        issue_refund(order_id=order.pk, amount_inr=Decimal(refund_inr), idempotency_key="part")
    payment = Payment.objects.get(order=order)
    assert payment.status == status
    event, _ = record_webhook_event(
        idempotency_key="evt-late",
        event_type="payment.captured",
        provider_order_id=payment.provider_order_id,
        provider_payment_id=payment.provider_payment_id,
    )
    assert event is not None
    assert process_payment_event(event.pk)

    payment.refresh_from_db()
    assert payment.status == status
    assert Refund.objects.get().amount_inr == Decimal(refund_inr)
    assert not ReconciliationMismatch.objects.exists()


def test_expiry_leaves_an_order_paid_in_the_meantime_alone() -> None:
    order = _pending_order()
    payment = initiate_payment(order=order)
    Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(hours=1))
    original = Order.objects.filter

    def pay_after_listing(*args, **kwargs):
        stale = original(*args, **kwargs)
        if "created_at__lte" in kwargs:
            list(stale)  # the job has read its list ...
            mark_payment_captured(  # ... and the customer pays before it gets to this order
                provider_order_id=payment.provider_order_id, provider_payment_id="pay_race"
            )
            stale = [order]
        return stale

    with mock.patch.object(Order.objects, "filter", side_effect=pay_after_listing):
        assert expire_unpaid_orders() == 0
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID


def test_staff_api_cancel_also_restores_stock_and_refunds() -> None:
    order = _paid_order()
    variant_id = order.lines.get().variant_id or 0
    before = InventoryLevel.objects.get(variant_id=variant_id).quantity_on_hand
    client = APIClient()
    client.force_authenticate(User.objects.create_superuser(email="s@avnnexora.in", password="x"))
    res = client.post(
        f"/api/v1/admin/orders/{order.pk}/transition/", {"to_status": "cancelled"}, format="json"
    )
    assert res.status_code == 200
    assert InventoryLevel.objects.get(variant_id=variant_id).quantity_on_hand == before + 1
    assert Refund.objects.count() == 1


def test_finance_finds_and_retries_a_failed_cancellation_refund_in_admin() -> None:
    order, settled = _paid_order("due"), _paid_order("ok")
    cancel_order(settled.pk)
    with _provider_down(_refused()):
        cancel_order(order.pk)
    finance = _staff(ROLE_FINANCE)
    page = finance.get(reverse("admin:orders_order_changelist") + "?refund_due=yes")
    assert order.order_number in page.content.decode()
    assert settled.order_number not in page.content.decode()

    with _provider_down(_refused()):
        page = _act(finance, "orders_order", "refund_cancelled_action", [order.pk])
    assert "insufficient balance" in page.content.decode()

    page = _act(finance, "orders_order", "refund_cancelled_action", [order.pk])
    assert "refund of INR 1180.00" in page.content.decode()
    assert Refund.objects.filter(payment__order=order).count() == 1
    assert not ReconciliationMismatch.objects.filter(resolved=False).exists()

    page = _act(finance, "orders_order", "refund_cancelled_action", [order.pk])
    assert "nothing left to refund" in page.content.decode()
    assert Refund.objects.filter(payment__order=order).count() == 1


def test_refund_that_fails_later_at_the_bank_can_be_sent_again() -> None:
    """The retry needs a new key: the old one would just return the failed refund."""
    order = _paid_order()
    issue_invoice_for_order(order_id=order.pk)
    cancel_order(order.pk)
    first = Refund.objects.get()
    apply_refund_status(provider_refund_id=first.provider_refund_id, status="failed")
    _act(_staff(ROLE_FINANCE), "orders_order", "refund_cancelled_action", [order.pk])
    assert Refund.objects.exclude(status="failed").get().amount_inr == Decimal("1180.00")
    assert CreditNote.objects.count() == 1  # the customer is credited once
    assert not ReconciliationMismatch.objects.filter(resolved=False).exists()


def test_refund_action_is_for_finance_and_cancelled_orders_only() -> None:
    order = _paid_order()
    page = _act(_staff(ROLE_FINANCE), "orders_order", "refund_cancelled_action", [order.pk])
    assert "only cancelled orders" in page.content.decode()
    with _provider_down(_refused()):
        cancel_order(order.pk)
    _act(_staff(ROLE_ORDER_MANAGER), "orders_order", "refund_cancelled_action", [order.pk])
    assert not Refund.objects.exists()
