"""Order emails survive an outage of Redis or the mail server (L-52)."""

from datetime import timedelta
from unittest import mock

import pytest
from django.core import mail
from django.db import transaction
from django.utils import timezone

from common.testing import make_order
from notifications.events import notify_order
from notifications.models import NotificationLog
from notifications.tasks import send_unsent_emails_task

pytestmark = pytest.mark.django_db
TO = "outbox@demo.invalid"


@pytest.fixture
def order():
    mail.outbox.clear()
    return make_order("599.00", customer_email=TO)


def _age(minutes: int) -> None:
    then = timezone.now() - timedelta(minutes=minutes)
    NotificationLog.objects.filter(recipient=TO).update(created_at=then, last_attempt_at=then)


def _notify(order, capture) -> None:
    with capture(execute=True):
        notify_order("order_paid", order)


def test_an_email_queued_while_redis_is_down_is_sent_later(
    order, django_capture_on_commit_callbacks
):
    with mock.patch(
        "notifications.tasks.send_queued_email_task.delay", side_effect=OSError("Redis down")
    ):
        _notify(order, django_capture_on_commit_callbacks)
    assert mail.outbox == []
    _age(10)
    send_unsent_emails_task()
    assert [m.to for m in mail.outbox] == [[TO]]
    _age(10)
    send_unsent_emails_task()
    assert len(mail.outbox) == 1  # once only
    assert NotificationLog.objects.get(recipient=TO).status == "sent"


def test_an_email_is_sent_after_the_mail_server_recovers(
    order, django_capture_on_commit_callbacks
):
    with mock.patch("notifications.services.send_email", side_effect=OSError("SMTP down")):
        _notify(order, django_capture_on_commit_callbacks)
    assert NotificationLog.objects.get(recipient=TO).status == "failed"
    _age(10)
    send_unsent_emails_task()
    assert len(mail.outbox) == 1
    assert NotificationLog.objects.get(recipient=TO).status == "sent"


def test_a_fresh_email_is_left_to_its_own_job(order, django_capture_on_commit_callbacks):
    with mock.patch("notifications.tasks.send_queued_email_task.delay"):
        _notify(order, django_capture_on_commit_callbacks)
    send_unsent_emails_task()
    assert mail.outbox == []


def test_an_email_is_given_up_after_two_days(order, django_capture_on_commit_callbacks):
    with mock.patch("notifications.tasks.send_queued_email_task.delay"):
        _notify(order, django_capture_on_commit_callbacks)
    _age(3 * 24 * 60)
    send_unsent_emails_task()
    assert mail.outbox == []


def test_old_failures_are_not_sent_after_the_update(order):
    """Rows written before this change have no saved order details, so they stay as they are."""
    NotificationLog.objects.create(recipient=TO, event_key="order_paid", status="failed")
    _age(10)
    send_unsent_emails_task()
    assert mail.outbox == []


def test_a_rolled_back_change_leaves_no_email_behind(order):
    with pytest.raises(RuntimeError), transaction.atomic():
        notify_order("order_paid", order)
        raise RuntimeError
    assert not NotificationLog.objects.filter(recipient=TO).exists()
