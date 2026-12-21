"""A missed ticket deadline is marked, and a person is told once (PROD-084)."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.utils import timezone

from accounts.rbac import ROLE_ADMIN, ROLE_SUPPORT_AGENT, ensure_rbac_groups
from audit.models import AuditLog
from support.models import SupportTicket
from support.services import create_ticket, set_ticket_status
from support.tasks import check_support_sla_breaches

pytestmark = pytest.mark.django_db


def _person(email: str, role: str):
    ensure_rbac_groups()
    user = get_user_model().objects.create_user(email=email, password="x-Pass-1", is_staff=True)
    user.groups.add(Group.objects.get(name=role))
    return user


def _ticket(late: bool) -> SupportTicket:
    ticket = create_ticket(
        customer=None,
        customer_email="buyer@demo.invalid",
        subject="Help",
        category=SupportTicket.CAT_TECHNICAL,
        body="Hello",
    )
    if late:
        past = timezone.now() - timedelta(hours=1)
        ticket.first_response_due_at = ticket.resolution_due_at = past
        ticket.save()
    return ticket


def test_a_late_ticket_is_marked_and_support_is_told_once(django_capture_on_commit_callbacks):
    _person("agent@demo.invalid", ROLE_SUPPORT_AGENT)
    _person("admin@demo.invalid", ROLE_ADMIN)
    late, on_time = _ticket(True), _ticket(False)
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        assert check_support_sla_breaches() == {
            "first_response_breached": 1,
            "resolution_breached": 1,
        }
        assert check_support_sla_breaches() == {
            "first_response_breached": 0,
            "resolution_breached": 0,
        }
    (message,) = mail.outbox
    assert message.to == ["agent@demo.invalid"]
    assert late.ticket_number in message.body and on_time.ticket_number not in message.body
    late.refresh_from_db()
    assert late.sla_first_response_breached and late.sla_resolution_breached


def test_without_an_agent_the_admins_are_told(django_capture_on_commit_callbacks):
    _person("admin@demo.invalid", ROLE_ADMIN)
    _ticket(True)
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        check_support_sla_breaches()
    assert [m.to for m in mail.outbox] == [["admin@demo.invalid"]]


def test_resolving_late_is_recorded_and_needs_the_right():
    agent = _person("agent@demo.invalid", ROLE_SUPPORT_AGENT)
    ticket = _ticket(True)
    done = set_ticket_status(ticket=ticket, actor=agent, status=SupportTicket.STATUS_RESOLVED)
    assert done.resolved_at and done.sla_resolution_breached
    assert AuditLog.objects.filter(action="ticket_status", object_id=str(ticket.pk)).exists()
    stranger = get_user_model().objects.create_user(email="x@demo.invalid", password="x-Pass-1")
    with pytest.raises(PermissionError):
        set_ticket_status(ticket=ticket, actor=stranger, status=SupportTicket.STATUS_OPEN)
