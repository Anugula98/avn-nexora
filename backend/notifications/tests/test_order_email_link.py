"""Order emails link to the order (owner 2026-12-22)."""

from decimal import Decimal

import pytest
from django.core import mail

from accounts.models import User
from notifications.events import notify_order
from notifications.models import EmailTemplate, NotificationLog
from notifications.services import send_queued_email
from orders.models import Order

pytestmark = pytest.mark.django_db


def _order(user: User | None = None) -> Order:
    return Order.objects.create(
        customer_email="asha@demo.invalid",
        user=user,
        subtotal_inr=Decimal("100.00"),
        tax_inr=Decimal("0.00"),
        total_inr=Decimal("100.00"),
    )


def _send(order: Order, django_capture_on_commit_callbacks) -> str:
    with django_capture_on_commit_callbacks(execute=True):
        notify_order(EmailTemplate.EVENT_ORDER_PAID, order)
    log = NotificationLog.objects.latest("pk")
    send_queued_email(log.pk)
    return str(mail.outbox[-1].body)


def test_a_guest_email_opens_the_tracking_page_with_the_code_after_the_hash(
    settings, django_capture_on_commit_callbacks
):
    settings.FRONTEND_URL = "https://shop.example.invalid"
    order = _order()
    body = _send(order, django_capture_on_commit_callbacks)
    link = (
        f"https://shop.example.invalid/tracking?order={order.order_number}"
        f"#code={order.lookup_token}"
    )
    assert link in body


def test_an_account_email_opens_the_order_page(settings, django_capture_on_commit_callbacks):
    settings.FRONTEND_URL = "https://shop.example.invalid"
    order = _order(User.objects.create_user(email="asha@demo.invalid"))
    body = _send(order, django_capture_on_commit_callbacks)
    assert f"https://shop.example.invalid/orders/{order.order_number}" in body
    assert order.lookup_token not in body


def test_an_email_saved_before_the_link_still_sends(settings):
    settings.FRONTEND_URL = "https://shop.example.invalid"
    log = NotificationLog.objects.create(
        recipient="asha@demo.invalid",
        event_key=EmailTemplate.EVENT_ORDER_PAID,
        status=NotificationLog.STATUS_QUEUED,
        context={"order_number": "AVN-1", "total_inr": "100.00"},
    )
    assert send_queued_email(log.pk) == NotificationLog.STATUS_SENT
    assert "https://shop.example.invalid/tracking" in mail.outbox[-1].body
