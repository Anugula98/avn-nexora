"""A warranty claim opens the support tickets about it (PROD-110)."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from common.testing import make_order, make_variant
from returns.services import file_warranty_claim, register_warranty
from support.models import SupportTicket
from support.services import create_ticket

pytestmark = pytest.mark.django_db


def test_the_claim_screen_links_to_its_tickets():
    register_warranty(
        order_id=make_order().pk,
        variant_id=make_variant().pk,
        serial_number="SN-110",
        customer_email="buyer@demo.invalid",
    )
    claim = file_warranty_claim(serial_number="SN-110", issue_description="No power")
    other = file_warranty_claim(serial_number="SN-110", issue_description="Fan noise")
    ticket = create_ticket(
        customer=None,
        customer_email="buyer@demo.invalid",
        subject="Printer does not start",
        category=SupportTicket.CAT_WARRANTY,
        body="No power",
        warranty_claim_id=claim.pk,
    )
    client = Client()
    client.force_login(
        get_user_model().objects.create_superuser(email="desk@demo.invalid", password=None)
    )
    session = client.session
    session["two_step"] = "done"
    session.save()

    link = reverse("admin:support_supportticket_change", args=[ticket.pk])
    page = client.get(reverse("admin:returns_warrantyclaim_change", args=[claim.pk]))
    assert page.status_code == 200
    assert link.encode() in page.content and ticket.ticket_number.encode() in page.content
    assert client.get(link).status_code == 200

    listing = client.get(reverse("admin:returns_warrantyclaim_changelist")).content
    assert listing.count(ticket.ticket_number.encode()) == 1
    other_page = client.get(reverse("admin:returns_warrantyclaim_change", args=[other.pk]))
    assert ticket.ticket_number.encode() not in other_page.content
