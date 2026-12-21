"""A mail from another address than the ticket's is not taken as the customer's (PROD-105)."""

import pytest

from support.models import SupportTicket, TicketMessage
from support.services import create_ticket, ingest_inbound_email

pytestmark = pytest.mark.django_db


@pytest.fixture
def ticket():
    ticket = create_ticket(
        customer=None,
        customer_email="Buyer@Example.com",
        subject="Broken nozzle",
        category=SupportTicket.CATEGORY_CHOICES[0][0],
        body="It arrived broken.",
    )
    SupportTicket.objects.filter(pk=ticket.pk).update(status=SupportTicket.STATUS_WAITING_CUSTOMER)
    return ticket


def _mail(ticket, sender, message_id):
    return ingest_inbound_email(
        from_email=sender,
        subject=f"Re: {ticket.ticket_number}",
        body="Please send it to my new address.",
        email_message_id=message_id,
    )


def test_the_customer_writes_to_the_ticket(ticket):
    msg = _mail(ticket, " buyer@example.com ", "<a@x>")
    assert (msg.direction, msg.body) == (
        TicketMessage.DIR_INBOUND,
        "Please send it to my new address.",
    )
    ticket.refresh_from_db()
    assert ticket.status == SupportTicket.STATUS_OPEN


def test_a_stranger_only_reaches_staff(ticket):
    msg = _mail(ticket, "someone@else.example", "<b@x>")
    assert msg.direction == TicketMessage.DIR_INTERNAL
    assert msg.sender is None
    assert msg.sender_email == "someone@else.example"
    assert msg.body.startswith("Mail from someone@else.example, not the customer's address.")
    ticket.refresh_from_db()
    assert ticket.status == SupportTicket.STATUS_OPEN  # staff still see that something came in
