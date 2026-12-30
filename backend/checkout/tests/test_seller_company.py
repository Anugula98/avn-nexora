"""The seller form holds the company, its contact details and its bank account."""

from __future__ import annotations

from importlib import import_module

import pytest
from django.apps import apps
from django.contrib.auth.models import Group
from django.core import mail
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ensure_rbac_groups
from audit.models import AuditLog
from checkout.models import Seller
from checkout.sellers import get_default_seller, public_company, seller_snapshot
from cms.models import AboutSettings
from cms.policy_values import fill_policy_values
from invoices.services import (
    _company_name,
    _seller_lines,
    _seller_name,
    _seller_owner,
    _seller_tax_number,
)
from notifications.services import dispatch_notification

pytestmark = pytest.mark.django_db
BANK = {
    "bank_ifsc": "abcd0123456",
    "bank_name": "Test Bank",
    "bank_city": "Bengaluru",
    "bank_branch": "Main Road",
    "bank_account_name": "AVN Nexora",
    "bank_account_number": "123456789012",
    "bank_account_type": "current",
}


ORDER = {"order_number": "AVN-1", "total_inr": "599.00"}


@pytest.fixture
def seller() -> Seller:
    row = get_default_seller()
    row.legal_name, row.trade_name, row.pan = "Asha Rao", "Asha & Co", "AABCA0000A"
    row.contact_email, row.contact_phone = "shop@example.com", "+91 98765 43210"
    row.address, row.city = "1 Main Road,\nBengaluru 560001", "Bengaluru"
    row.save()
    return row


@pytest.fixture
def finance(client):
    ensure_rbac_groups()
    user = User.objects.create_user(email="co@avnnexora.in", password="x-2026-Pass", is_staff=True)
    user.groups.add(Group.objects.get(name=ROLE_FINANCE))
    client.force_login(user)
    return client


def _post(client, seller, **changes):
    url = reverse("admin:checkout_seller_change", args=[seller.pk])
    form = client.get(url).context["adminform"].form
    data = {k: v if isinstance(v, list) else v or "" for k, v in form.initial.items()}
    return client.post(url, {**data, "tax_registration": "pan", **changes})


def test_the_bank_form_is_saved_and_never_logged(finance, seller) -> None:
    response = _post(finance, seller, **BANK, confirm_account_number="123456789012")
    assert response.status_code == 302
    seller.refresh_from_db()
    assert seller.bank_ifsc == "ABCD0123456"
    assert "Account number: 123456789012" in seller.bank_details
    entry = AuditLog.objects.get(model_name="checkout.Seller", action="update")
    logged = str([entry.old_values, entry.new_values])
    assert "123456789012" not in logged and "ABCD0123456" not in logged
    # Another edit does not ask for the number again.
    assert _post(finance, seller, city="Mysuru").status_code == 302


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"confirm_account_number": "123456789013"}, "confirm_account_number"),
        ({"confirm_account_number": ""}, "confirm_account_number"),
        ({"bank_ifsc": "ABCD1123456"}, "bank_ifsc"),
        ({"bank_ifsc": ""}, "bank_ifsc"),
        ({"bank_account_number": "12AB"}, "bank_account_number"),
        ({"bank_account_name": ""}, "bank_account_name"),
        ({"contact_phone": "call me"}, "contact_phone"),
        ({"trade_name": ""}, "trade_name"),
    ],
)
def test_wrong_or_half_filled_details_are_refused(finance, seller, changes, field) -> None:
    data = {**BANK, "confirm_account_number": "123456789012", **changes}
    response = _post(finance, seller, **data)
    assert response.status_code == 200
    assert field in response.context["adminform"].form.errors
    seller.refresh_from_db()
    assert seller.bank_account_number == ""


def test_the_shop_reads_the_seller_and_not_the_older_settings(seller) -> None:
    AboutSettings.objects.create(contact_email="old@example.com", contact_phone="1")
    seller.contact_phone = ""
    seller.save()
    contact = APIClient().get("/api/v1/cms/about/").json()["contact"]
    assert contact["company_name"] == "Asha & Co"
    assert contact["email"] == "shop@example.com"
    assert contact["phone"] == ""  # cleared in the seller: the old one does not come back
    assert contact["address"] == "1 Main Road, Bengaluru 560001"
    assert "bank" not in str(contact)


def test_policies_and_emails_use_the_seller(seller) -> None:
    seller.legal_name_places = ["policies"]
    seller.save()
    text = "{{company_name}} ({{legal_name}}), {{company_address}}: {{company_email}}"
    assert fill_policy_values(text, html=True) == (
        "Asha &amp; Co (Asha Rao), 1 Main Road, Bengaluru 560001: "
        '<a href="mailto:shop@example.com">shop@example.com</a>'
    )
    assert fill_policy_values(text).startswith("Asha & Co (")
    dispatch_notification(event_key="order_placed", recipient_email="a@example.com", context=ORDER)
    assert mail.outbox[-1].body.endswith("Asha & Co\nshop@example.com | +91 98765 43210")


def test_the_invoice_names_the_company_and_the_legal_seller(seller) -> None:
    kept = seller_snapshot(seller)
    assert _seller_name(kept) == "Asha & Co (Asha Rao)"
    tax_number = _seller_tax_number(kept)
    # Two names in one size (E-Commerce Rules 2020, rule 4(14)).
    assert (_company_name(kept), _seller_owner(kept)) == ("Asha & Co", "Asha Rao")
    assert _seller_lines(kept) == [
        "1 Main Road, Bengaluru 560001",
        tax_number,
        "shop@example.com | +91 98765 43210",
    ]
    for name in ("contact_email", "contact_phone"):  # an invoice from before
        kept.pop(name)
    assert (_seller_name(kept), _seller_lines(kept)) == ("Asha Rao", [tax_number])


def test_the_invoice_shows_the_pan_until_there_is_a_gstin(seller) -> None:
    kept = seller_snapshot(seller)
    assert _seller_tax_number(kept) == "PAN: AABCA0000A, not registered for GST"
    assert _seller_tax_number({**kept, "gstin": "29AABCA0000A1ZT"}) == "GSTIN: 29AABCA0000A1ZT"
    kept.pop("pan")  # an old record without one
    assert _seller_tax_number(kept) == "not registered for GST"


def test_the_migration_moves_the_about_details_once() -> None:
    seller = get_default_seller()
    Seller.objects.filter(pk=seller.pk).update(support_hours="Mon-Fri")
    AboutSettings.objects.create(
        contact_email="old@example.com", contact_phone="ask us", support_hours="Always"
    )
    move = import_module("checkout.migrations.0014_seller_details_from_about").copy_details
    move(apps, None)
    seller.refresh_from_db()
    assert (seller.contact_email, seller.contact_phone) == ("old@example.com", "")
    assert (seller.support_hours, seller.trade_name) == ("Mon-Fri", "AVN Nexora")
    assert public_company()["company_name"] == "AVN Nexora"
