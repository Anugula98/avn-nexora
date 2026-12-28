"""Customer emails for order events (L-28, found in the local Razorpay run on 2026-12-11).

Templates existed for every event below, but nothing sent them: customers got no email when they
paid, when the order shipped or was delivered, or when a refund was issued. Emails are queued only
after the database transaction commits, so a rolled-back change never emails anyone, and a mail
failure never undoes the order change.
"""

from decimal import Decimal
from unittest import mock

import pytest
from django.core import mail
from django.db import transaction

from invoices.models import Invoice
from notifications.models import NotificationLog
from orders.models import Order
from orders.services import transition
from payments.services import issue_refund, mark_payment_captured
from returns.services import approve_return_request, create_return_request
from returns.tests.test_returns import _setup_delivered_order
from shipping.models import Shipment

pytestmark = pytest.mark.django_db

CUSTOMER = "ret@avnnexora.in"  # set by _setup_delivered_order


def subjects() -> list[str]:
    return [str(m.subject) for m in mail.outbox]


@pytest.fixture
def order_flow(tmp_path, settings, django_capture_on_commit_callbacks):
    settings.MEDIA_ROOT = tmp_path
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        order, var, _ = _setup_delivered_order("printer")
    return order, var


def test_paid_invoice_shipped_and_delivered_emails(order_flow):
    order, _ = order_flow
    n = order.order_number
    invoice = f"Invoice {Invoice.objects.get(order=order).invoice_number} for order {n}"
    assert subjects() == [
        f"Order confirmed: {n}",
        invoice,
        f"We are preparing your order {n}",
        f"Shipped: your order {n}",
        f"Delivered: your order {n}",
    ]
    assert all(m.to == [CUSTOMER] for m in mail.outbox)
    assert "1180.00" in mail.outbox[0].body
    assert NotificationLog.objects.filter(recipient=CUSTOMER, status="sent").count() == 5


def test_shipped_email_names_the_awb(tmp_path, settings, django_capture_on_commit_callbacks):
    settings.MEDIA_ROOT = tmp_path
    order, _, _ = _setup_delivered_order("printer")  # emails from setup are not captured
    order.status = Order.STATUS_PROCESSING
    order.save(update_fields=["status"])
    Shipment.objects.create(order=order, awb_number="AWB-TEST-123")
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        transition(order.pk, Order.STATUS_SHIPPED)
    assert subjects() == [f"Shipped: your order {order.order_number}"]
    assert "AWB-TEST-123" in mail.outbox[0].body


def test_paying_twice_sends_one_email(order_flow, django_capture_on_commit_callbacks):
    order, _ = order_flow
    from payments.models import Payment

    payment = Payment.objects.get(order=order)
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        mark_payment_captured(
            provider_order_id=payment.provider_order_id, provider_payment_id="pay_ret_1"
        )
    assert mail.outbox == []


def test_return_approved_and_refund_issued_emails(order_flow, django_capture_on_commit_callbacks):
    order, var = order_flow
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        ret = create_return_request(
            order_id=order.pk, items=[{"variant_id": var.pk, "quantity": 1}], reason="defective"
        )
        approved = approve_return_request(return_id=ret.pk)
        issue_refund(order_id=order.pk, amount_inr=Decimal("500.00"), idempotency_key="mail-1")
    n = order.order_number
    assert subjects() == [
        f"Return request received for order {n}",
        f"Return approved for order {n}",
        f"Refund of ₹500.00 for order {n}",
    ]
    assert approved.return_awb in mail.outbox[1].body
    assert "500.00" in mail.outbox[2].body


def test_rolled_back_change_sends_nothing(order_flow, django_capture_on_commit_callbacks):
    order, _ = order_flow
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        with pytest.raises(RuntimeError), transaction.atomic():
            create_and_approve = create_return_request(
                order_id=order.pk, items=[{"variant_id": None, "quantity": 1}], reason="defective"
            )
            approve_return_request(return_id=create_and_approve.pk)
            raise RuntimeError("rolled back")
    assert mail.outbox == []


def test_mail_failure_does_not_undo_the_order_change(
    tmp_path, settings, django_capture_on_commit_callbacks
):
    settings.MEDIA_ROOT = tmp_path
    with mock.patch("notifications.services.send_email", side_effect=OSError("SMTP down")):
        with django_capture_on_commit_callbacks(execute=True):
            order, _, _ = _setup_delivered_order("printer")
    order.refresh_from_db()
    assert order.status == Order.STATUS_DELIVERED
    assert NotificationLog.objects.filter(recipient=CUSTOMER, status="failed").exists()


def test_order_without_email_sends_nothing(order_flow, django_capture_on_commit_callbacks):
    order, _ = order_flow
    Order.objects.filter(pk=order.pk).update(customer_email="")
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        transition(order.pk, Order.STATUS_RETURN_REQUESTED)
        transition(order.pk, Order.STATUS_DELIVERED)
    assert mail.outbox == []
