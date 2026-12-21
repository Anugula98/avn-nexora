"""Statuses of quotes, parcels, companies and tickets change only through their steps
(PROD-085), and merging tags needs the right to change tags (PROD-106)."""

import uuid

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core import mail
from django.test import Client, RequestFactory
from django.urls import reverse
from taggit.models import Tag

from b2b.models import (
    Organisation,
    PurchaseOrder,
    PurchaseOrderLineItem,
    RequestForQuote,
    RFQLineItem,
)
from quotations.models import QuoteRequest
from shipping.models import Shipment, ShipmentItem, TrackingEvent
from support.models import SupportTicket, TicketMessage
from support.services import create_ticket

pytestmark = pytest.mark.django_db
LOCKED = [
    QuoteRequest,
    Shipment,
    ShipmentItem,
    TrackingEvent,
    RequestForQuote,
    RFQLineItem,
    PurchaseOrder,
    PurchaseOrderLineItem,
    SupportTicket,
    TicketMessage,
]


@pytest.fixture
def boss():
    return get_user_model().objects.create_superuser(email="boss@demo.invalid", password="x-Pass-1")


@pytest.fixture
def client(boss):
    client = Client()
    client.force_login(boss)
    return client


@pytest.fixture
def quote(boss):
    return QuoteRequest.objects.create(
        customer=boss,
        customer_email="buyer@demo.invalid",
        configuration_id=uuid.uuid4(),
        model_file_id=uuid.uuid4(),
    )


def _act(client, model, action, obj, **data):
    url = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_changelist")
    body = {"action": action, "_selected_action": [str(obj.pk)], **data}
    return client.post(url, body, follow=True)


@pytest.mark.parametrize("model", LOCKED)
def test_even_a_superuser_cannot_add_delete_import_or_type_a_status(model, boss):
    request = RequestFactory().get("/")
    request.user = boss
    model_admin = admin.site._registry[model]
    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_delete_permission(request)
    assert not model_admin.has_import_csv_permission(request)
    names = {field.name for field in model._meta.fields}
    if "status" in names:
        assert "status" in model_admin.get_readonly_fields(request, model())


def test_a_company_can_be_corrected_but_not_verified_by_hand(client):
    org = Organisation.objects.create(
        legal_name="Old", gstin="29ABCDE1234F1Z5", address_line1="1 Road", city="Bengaluru",
        state="Karnataka", pin_code="560001",
    )
    data = {
        "legal_name": "New", "gstin": org.gstin, "address_line1": "1 Road", "city": "Bengaluru",
        "state": "Karnataka", "pin_code": "560001", "status": Organisation.STATUS_VERIFIED,
        "memberships-TOTAL_FORMS": "0", "memberships-INITIAL_FORMS": "0",
    }
    client.post(reverse("admin:b2b_organisation_change", args=[org.pk]), data)
    org.refresh_from_db()
    assert (org.legal_name, org.status) == ("New", Organisation.STATUS_PENDING)
    assert client.get(reverse("admin:b2b_organisation_import_csv_action")).status_code == 403
    _act(client, Organisation, "suspend_organisations_action", org)
    org.refresh_from_db()
    assert org.status == Organisation.STATUS_SUSPENDED


def test_staff_send_a_quote_from_the_admin(client, quote, django_capture_on_commit_callbacks):
    _act(client, QuoteRequest, "start_review_action", quote)
    page = _act(client, QuoteRequest, "send_quote_action", quote)
    assert b"final_subtotal_inr" in page.content
    bad = {"apply": "1", "final_subtotal_inr": "-5", "shipping_inr": "0"}
    _act(client, QuoteRequest, "send_quote_action", quote, **bad)
    quote.refresh_from_db()
    assert quote.status == QuoteRequest.STATUS_UNDER_REVIEW
    good = {"apply": "1", "final_subtotal_inr": "1000", "shipping_inr": "80"}
    with django_capture_on_commit_callbacks(execute=True):
        _act(client, QuoteRequest, "send_quote_action", quote, **good)
    quote.refresh_from_db()
    assert quote.status == QuoteRequest.STATUS_QUOTED
    assert quote.final_total_inr >= 1080
    assert [m.to for m in mail.outbox] == [["buyer@demo.invalid"]]
    steps = list(quote.status_history.values_list("to_status", flat=True))
    assert sorted(steps) == ["quoted", "under_review"]


def test_a_paid_quote_cannot_be_rejected(client, quote):
    QuoteRequest.objects.filter(pk=quote.pk).update(status=QuoteRequest.STATUS_PAID)
    _act(client, QuoteRequest, "reject_quotes_action", quote)
    quote.refresh_from_db()
    assert quote.status == QuoteRequest.STATUS_PAID


def test_ticket_steps_set_the_dates(client):
    ticket = create_ticket(
        customer=None, customer_email="b@demo.invalid", subject="Help",
        category=SupportTicket.CAT_TECHNICAL, body="Hello",
    )
    _act(client, SupportTicket, "start_tickets_action", ticket)
    ticket.refresh_from_db()
    assert ticket.status == SupportTicket.STATUS_IN_PROGRESS and ticket.resolved_at is None
    _act(client, SupportTicket, "close_tickets_action", ticket)
    ticket.refresh_from_db()
    assert ticket.status == SupportTicket.STATUS_CLOSED and ticket.resolved_at


def test_merging_tags_needs_the_right_to_change_tags(client):
    tag = Tag.objects.create(name="Old", slug="old")
    viewer = get_user_model().objects.create_user(
        email="viewer@demo.invalid", password="x-Pass-1", is_staff=True
    )
    viewer.user_permissions.add(Permission.objects.get(codename="view_tag"))
    limited = Client()
    limited.force_login(viewer)
    _act(limited, Tag, "render_tag_form", tag)
    assert "selected_tag_ids" not in limited.session
    url = reverse("admin:taggit_tag_merge_tags")
    assert limited.post(url, {"new_tag_name": "New"}).status_code == 403
    assert not Tag.objects.filter(name="New").exists()
    assert _act(client, Tag, "render_tag_form", tag).status_code == 200
