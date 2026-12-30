"""The 2027 policy texts: drafts first, and always with the seller's present GST status."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.db import models
from django.utils import timezone

from audit.models import AuditLog
from audit.services import record_audit_event
from audit.tasks import forget_old_internet_addresses_task
from checkout.models import Seller
from checkout.sellers import get_default_seller
from cms.policy_values import fill_policy_values
from editorial.models import PolicyPage
from editorial.policy_texts import POLICY_TEXTS
from support.models import SupportTicket
from support.services import create_ticket
from support.tasks import purge_old_tickets_task

pytestmark = pytest.mark.django_db


def test_the_texts_come_as_drafts_and_leave_the_live_pages_alone() -> None:
    call_command("seed_storefront", publish=True)
    terms = PolicyPage.objects.get(slug="terms")
    terms.policy_text = "<p>Old text</p>"
    terms.save_revision().publish()
    call_command("prepare_policies")
    call_command("prepare_policies")  # again: no second page
    assert PolicyPage.objects.filter(slug__in=POLICY_TEXTS).count() == len(POLICY_TEXTS)
    terms.refresh_from_db()
    assert terms.live and terms.policy_text == "<p>Old text</p>"
    draft = terms.get_latest_revision_as_object()
    assert "{{gst_statement}}" in draft.policy_text
    draft.save_revision().publish()
    terms.refresh_from_db()
    assert "{{gst_statement}}" in terms.policy_text
    assert not PolicyPage.objects.get(slug="fair-shopping").live


@pytest.mark.parametrize("slug", POLICY_TEXTS)
def test_every_value_is_filled_in(slug) -> None:
    get_default_seller()
    text = fill_policy_values(POLICY_TEXTS[slug][1], html=True)
    assert "{{" not in text
    assert ("[" in text) is (slug == "fair-shopping")  # only the audit waits for a name


def test_the_terms_follow_the_gstin() -> None:
    get_default_seller()
    text = POLICY_TEXTS["terms"][1]
    Seller.objects.update(gstin="")
    assert "We are not registered for GST" in fill_policy_values(text, html=True)
    Seller.objects.update(gstin="29XXXXX0000X1Z4")
    shown = fill_policy_values(text, html=True)
    assert "GSTIN 29XXXXX0000X1Z4" in shown and "not registered" not in shown


def test_old_tickets_and_addresses_go_and_the_rest_stays() -> None:
    old, open_one, recent = (
        create_ticket(
            customer=None, customer_email="a@example.com", subject=s, category="product", body="x"
        )
        for s in ("old", "open", "recent")
    )
    long_ago = timezone.now() - timedelta(days=731)
    closed = SupportTicket.STATUS_CLOSED
    SupportTicket.objects.filter(pk=old.pk).update(status=closed, updated_at=long_ago)
    SupportTicket.objects.filter(pk=open_one.pk).update(updated_at=long_ago)
    SupportTicket.objects.filter(pk=recent.pk).update(status=closed)
    assert purge_old_tickets_task() == 1
    assert set(SupportTicket.objects.values_list("subject", flat=True)) == {"open", "recent"}

    AuditLog.objects.all()
    entries = [
        record_audit_event(action="login", model_name="x", ip_address="203.0.113.5")
        for _ in range(2)
    ]
    models.QuerySet(AuditLog).filter(pk=entries[0].pk).update(
        created_at=timezone.now() - timedelta(days=366)
    )
    assert forget_old_internet_addresses_task() >= 1
    found = {e.pk: e.ip_address for e in AuditLog.objects.filter(pk__in=[e.pk for e in entries])}
    assert found == {entries[0].pk: None, entries[1].pk: "203.0.113.5"}
