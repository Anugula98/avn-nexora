"""Quote, workshop and support emails wait in the saved queue when the mail server fails
(PROD-097)."""

import uuid
from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.db import transaction
from django.utils import timezone

from accounts.rbac import ROLE_MANUFACTURING_OPERATOR, ensure_rbac_groups
from manufacturing.models import Printer
from manufacturing.services import send_due_maintenance_reminders
from notifications.events import queue_email
from notifications.models import EmailTemplate, NotificationLog
from notifications.tasks import send_unsent_emails_task
from quotations.models import QuoteRequest
from quotations.services import send_manual_quote
from support.models import SupportTicket, TicketMessage
from support.services import create_ticket, reply_to_ticket

pytestmark = pytest.mark.django_db
TO = "waiting@demo.invalid"
DOWN = "notifications.services.send_email"


@pytest.fixture
def boss():
    return get_user_model().objects.create_superuser(email="boss@demo.invalid", password="x-Pass-1")


def _quote(customer) -> QuoteRequest:
    return QuoteRequest.objects.create(
        customer=customer,
        customer_email=TO,
        configuration_id=uuid.uuid4(),
        model_file_id=uuid.uuid4(),
    )


def _mail_server_comes_back() -> None:
    then = timezone.now() - timedelta(minutes=10)
    NotificationLog.objects.update(created_at=then, last_attempt_at=then)
    send_unsent_emails_task()


def _send_quote(boss) -> None:
    send_manual_quote(quote=_quote(boss), actor=boss, final_subtotal_inr=Decimal("100"))


def _remind(boss) -> None:
    Printer.objects.create(
        name="DEMO printer", next_maintenance_due_at=timezone.now() - timedelta(hours=1)
    )
    ensure_rbac_groups()
    worker = get_user_model().objects.create_user(email=TO, password="x-Pass-1")
    worker.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))
    send_due_maintenance_reminders()


def _reply(boss) -> None:
    ticket = create_ticket(
        customer=None,
        customer_email=TO,
        subject="Help",
        category=SupportTicket.CAT_TECHNICAL,
        body="Hello",
    )
    reply_to_ticket(
        ticket=ticket, actor=boss, body="Answer {x}", direction=TicketMessage.DIR_OUTBOUND
    )


@pytest.mark.parametrize("work", [_send_quote, _remind, _reply])
def test_an_email_arrives_after_the_mail_server_recovers(
    work, boss, django_capture_on_commit_callbacks
):
    with mock.patch(DOWN, side_effect=OSError("SMTP down")):
        with django_capture_on_commit_callbacks(execute=True):
            work(boss)
    assert mail.outbox == []
    _mail_server_comes_back()
    assert TO in [address for message in mail.outbox for address in message.to]
    count = len(mail.outbox)
    _mail_server_comes_back()
    assert len(mail.outbox) == count  # once only


def test_text_is_sent_as_written_without_a_template(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        queue_email(recipients=[TO, " "], subject="Two\nlines", body="Keep {braces}")
    (message,) = mail.outbox
    assert (message.subject, message.body) == ("Two lines", "Keep {braces}")
    assert not EmailTemplate.objects.filter(event_key="direct").exists()


def test_a_rolled_back_change_leaves_no_email(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        with pytest.raises(RuntimeError), transaction.atomic():
            queue_email(recipients=[TO], subject="s", body="b")
            raise RuntimeError
    assert mail.outbox == [] and not NotificationLog.objects.exists()
