"""P1.1: one legal seller behind every order and invoice."""

from __future__ import annotations

import io
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, connection, connections, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import ProtectedError
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ensure_rbac_groups
from audit.models import AuditLog
from checkout.checks import check_seller_details
from checkout.models import Seller
from checkout.sellers import get_default_seller
from checkout.tax import TaxLineInput, calculate_gst_for_lines
from common.testing import make_order
from invoices.models import InvoiceCounter
from invoices.services import (
    get_financial_year,
    issue_credit_note,
    issue_invoice_for_order,
    next_sequential_number,
)
from orders.models import Order, OrderAddress, OrderLine
from tax.models import TaxJurisdiction

pytestmark = pytest.mark.django_db(transaction=True)

API = "/api/v1/admin/checkout/seller-settings/"
SECOND = {"legal_name": "Second Ltd", "invoice_prefix": "SEC", "credit_note_prefix": "SCN"}


@pytest.fixture(autouse=True)
def _media(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path


def _invoiceable_order(**extra) -> Order:
    order = make_order("1000.00", "180.00", **extra)
    OrderAddress.objects.create(
        order=order,
        recipient_name="A",
        phone="9999999999",
        line1="MG Rd",
        city="Bengaluru",
        state="Karnataka",
        pin_code="560001",
    )
    OrderLine.objects.create(
        order=order,
        sku="S",
        name="N",
        variant_title="T",
        quantity=1,
        unit_price_inr=Decimal("1000.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="3916",
        line_total_inr=Decimal("1000.00"),
    )
    return order


def _finance() -> APIClient:
    ensure_rbac_groups()
    user = User.objects.create_user(email="seller-fin@avnnexora.in", password="x-Fin-Pass-2026")
    user.groups.add(Group.objects.get(name=ROLE_FINANCE))
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_every_order_and_invoice_belongs_to_the_default_seller() -> None:
    invoice = issue_invoice_for_order(order_id=_invoiceable_order().pk)
    seller = get_default_seller()
    assert invoice.order.seller == invoice.seller == seller
    assert seller.is_default
    with pytest.raises(ProtectedError):
        seller.delete()


def test_database_rejects_an_order_without_a_seller() -> None:
    order = make_order()
    with pytest.raises(IntegrityError), transaction.atomic():
        Order.objects.filter(pk=order.pk).update(seller=None)


def test_database_rejects_two_default_sellers() -> None:
    get_default_seller()
    second = Seller.objects.create(**SECOND)
    assert second.is_default is False
    with pytest.raises(IntegrityError), transaction.atomic():
        Seller.objects.filter(pk=second.pk).update(is_default=True)


def test_the_only_default_cannot_be_switched_off() -> None:
    seller = get_default_seller()
    seller.is_default = False
    seller.save()
    seller.refresh_from_db()
    assert seller.is_default is True


def test_concurrent_first_use_creates_one_default_seller() -> None:
    Seller.objects.all().delete()

    def first_use(_: int) -> int:
        try:
            return get_default_seller().pk
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert len(set(pool.map(first_use, range(8)))) == 1
    assert Seller.objects.count() == 1


def test_editing_the_seller_never_changes_an_issued_invoice() -> None:
    seller = get_default_seller()
    seller.legal_name, seller.gstin, seller.address = "Old Name", "29AAAAA0000A1ZY", "Old Street"
    seller.save()
    invoice = issue_invoice_for_order(order_id=_invoiceable_order().pk)
    with open(invoice.pdf_path, "rb") as fh:
        pdf = fh.read()

    res = _finance().patch(API, {"legal_name": "New Name", "address": "New Street"}, format="json")
    assert res.status_code == 200, res.content

    again = issue_invoice_for_order(order_id=invoice.order_id)
    assert again.pk == invoice.pk
    snapshot = again.seller_snapshot
    assert (snapshot["legal_name"], snapshot["gstin"], snapshot["address"]) == (
        "Old Name",
        "29AAAAA0000A1ZY",
        "Old Street",
    )
    with open(again.pdf_path, "rb") as fh:
        assert fh.read() == pdf


def test_100_concurrent_orders_give_100_consecutive_invoice_numbers() -> None:
    order_ids = [_invoiceable_order().pk for _ in range(100)]

    def issue(order_id: int) -> str:
        try:
            return issue_invoice_for_order(order_id=order_id).invoice_number
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=20) as pool:
        numbers = set(pool.map(issue, order_ids))
    year = get_financial_year()
    assert numbers == {f"INV/{year[2:]}/{i:06d}" for i in range(1, 101)}


def test_a_second_seller_has_its_own_invoice_and_credit_note_series() -> None:
    get_default_seller()
    second = Seller.objects.create(**SECOND)
    year = get_financial_year()
    ours = issue_invoice_for_order(order_id=_invoiceable_order().pk)
    theirs = issue_invoice_for_order(order_id=_invoiceable_order(seller=second).pk)
    ours2 = issue_invoice_for_order(order_id=_invoiceable_order().pk)
    assert [i.invoice_number for i in (ours, theirs, ours2)] == [
        f"INV/{year[2:]}/000001",
        f"SEC/{year[2:]}/000001",
        f"INV/{year[2:]}/000002",
    ]
    assert theirs.seller_snapshot["legal_name"] == "Second Ltd"
    note = issue_credit_note(invoice_id=theirs.pk, amount_inr=Decimal("10.00"), reason="x")
    assert note.credit_note_number == f"SCN/{year[2:]}/000001"
    assert InvoiceCounter.objects.filter(seller=second).count() == 2


def test_two_sellers_cannot_share_an_invoice_prefix() -> None:
    get_default_seller()
    with pytest.raises(IntegrityError), transaction.atomic():
        Seller.objects.create(**{**SECOND, "invoice_prefix": "INV"})


def test_invoice_and_credit_note_numbers_fit_the_16_characters_gst_allows() -> None:
    assert next_sequential_number(doc_type="invoice", financial_year="2026-27") == (
        "INV/26-27/000001"
    )
    assert next_sequential_number(doc_type="credit_note", financial_year="2026-27") == (
        "CN/26-27/000001"
    )
    with pytest.raises(ValidationError):
        Seller(invoice_prefix="LONG").clean_fields(exclude=["credit_note_prefix"])


def test_a_series_that_started_with_a_long_prefix_keeps_its_format() -> None:
    InvoiceCounter.objects.create(
        seller=get_default_seller(),
        financial_year="2026-27",
        doc_type="invoice",
        prefix="AVN-INV",
        last_number=7,
    )
    assert next_sequential_number(doc_type="invoice", financial_year="2026-27") == (
        "AVN-INV/2026-27/000008"
    )
    assert next_sequential_number(doc_type="invoice", financial_year="2027-28") == (
        "INV/27-28/000001"
    )


def test_the_migration_shortens_long_prefixes_only() -> None:
    before = [("checkout", "0010_alter_seller_address_alter_seller_bank_details_and_more")]
    get_default_seller()
    second = Seller.objects.create(**{**SECOND, "invoice_prefix": "S2"})
    executor = MigrationExecutor(connection)
    after = executor.loader.graph.leaf_nodes("checkout")  # the newest: later tests need it
    executor.migrate(before)
    try:
        old = executor.loader.project_state(before).apps.get_model("checkout", "Seller")
        old.objects.filter(is_default=True).update(
            invoice_prefix="AVN-INV", credit_note_prefix="AVN-CN"
        )
        old.objects.filter(pk=second.pk).update(credit_note_prefix="AVN-CN-2")
    finally:
        MigrationExecutor(connection).migrate(after)
    first = get_default_seller()
    second.refresh_from_db()
    assert (first.invoice_prefix, first.credit_note_prefix) == ("INV", "CN")
    assert (second.invoice_prefix, second.credit_note_prefix) == ("S2", "C2")


def test_changing_the_prefix_does_not_split_this_years_series() -> None:
    first = next_sequential_number(doc_type="invoice", financial_year="2026-27")
    Seller.objects.filter(is_default=True).update(invoice_prefix="NEW")
    assert next_sequential_number(doc_type="invoice", financial_year="2026-27") == first[:-1] + "2"
    assert next_sequential_number(doc_type="invoice", financial_year="2027-28").startswith("NEW/")


@pytest.mark.parametrize("jurisdictions", ["seeded", "missing"])
@pytest.mark.parametrize(("buyer", "same"), [("Karnataka", True), ("Kerala", False)])
def test_tax_split_uses_the_seller_state_code(jurisdictions, buyer, same) -> None:
    TaxJurisdiction.objects.all().delete()
    if jurisdictions == "seeded":
        TaxJurisdiction.objects.create(state_code="29", state_name="Karnataka")
        TaxJurisdiction.objects.create(state_code="32", state_name="Kerala")
    line = TaxLineInput(1, Decimal("1000.00"), Decimal("0.00"), Decimal("18.00"))
    tax = calculate_gst_for_lines(
        lines=[line], seller_state=get_default_seller().state_code, buyer_state=buyer
    )
    assert (tax.cgst_inr, tax.igst_inr) == (
        (Decimal("90.00"), Decimal("0.00")) if same else (Decimal("0.00"), Decimal("180.00"))
    )


def test_invoice_tax_follows_the_code_of_the_orders_seller() -> None:
    get_default_seller()
    kerala = Seller.objects.create(**SECOND, state_name="Kerala", state_code="32")
    invoice = issue_invoice_for_order(order_id=_invoiceable_order(seller=kerala).pk)  # to Karnataka
    assert (invoice.igst_inr, invoice.cgst_inr) == (Decimal("180.00"), Decimal("0.00"))


def test_editing_through_the_api_is_audited_without_bank_details() -> None:
    Seller.objects.filter(pk=get_default_seller().pk).update(pan="AABCA0000A")
    res = _finance().patch(
        API, {"legal_name": "Real Ltd", "bank_details": "A/C 1234567890"}, format="json"
    )
    assert res.status_code == 200, res.content
    entry = AuditLog.objects.get(model_name="checkout.Seller", action="update")
    assert entry.actor_email == "seller-fin@avnnexora.in"
    assert entry.new_values["legal_name"] == "Real Ltd"
    assert entry.old_values["legal_name"] == "AVN Nexora"
    assert "1234567890" not in str([entry.old_values, entry.new_values])
    assert "bank_details" in entry.new_values


def test_finance_edits_in_admin_are_audited_and_the_default_flag_is_locked(client) -> None:
    ensure_rbac_groups()
    seller = get_default_seller()
    Seller.objects.filter(pk=seller.pk).update(pan="AABCA0000A")
    user = User.objects.create_user(
        email="seller-adm@avnnexora.in", password="x-Fin-Pass-2026", is_staff=True
    )
    user.groups.add(Group.objects.get(name=ROLE_FINANCE))
    client.force_login(user)
    url = reverse("admin:checkout_seller_change", args=[seller.pk])
    page = client.get(url)
    assert page.status_code == 200
    initial = page.context["adminform"].form.initial
    data = {k: v if isinstance(v, list) else v or "" for k, v in initial.items()}
    data.update(
        legal_name="Admin Ltd",
        trade_name="Admin Shop",
        bank_ifsc="abcd0123456",
        bank_name="Test Bank",
        bank_account_name="Admin Shop",
        bank_account_number="999888777",
        confirm_account_number="999888777",
        is_default="",
        tax_registration="pan",
    )
    assert client.post(url, data).status_code == 302
    seller.refresh_from_db()
    assert (seller.legal_name, seller.is_default) == ("Admin Ltd", True)
    entry = AuditLog.objects.get(model_name="checkout.Seller", action="update")
    assert entry.actor_email == user.email and "999888777" not in str(entry.new_values)
    assert client.get(reverse("admin:checkout_seller_add")).status_code == 403
    assert client.post(reverse("admin:checkout_seller_delete", args=[seller.pk])).status_code == 403


@pytest.mark.parametrize(
    "data",
    [
        {"state_code": "32"},  # Kerala's code, but the name says Karnataka
        {"pan": "NOTAPAN"},
        {"gstin": "32AABCA0000A1Z6"},  # registered in another state
        {"gstin": "29AABCA0000A1ZT", "pan": "ZZZZZ9999Z"},  # GSTIN contains another PAN
        {"gstin": "29AABCA0000A1Z5"},  # typo: the last character does not match
        {"gstin": "29AABCA0000"},  # too short
        {"gstin": "", "pan": ""},  # neither: a seller needs at least a PAN
    ],
)
def test_contradicting_tax_details_are_refused(data) -> None:
    # A seller with valid details, so each case fails for its own reason only.
    Seller.objects.filter(pk=get_default_seller().pk).update(pan="AABCA0000A")
    assert _finance().patch(API, data, format="json").status_code == 400


def test_warning_while_placeholder_details_remain() -> None:
    seller = get_default_seller()
    warning = check_seller_details(None, databases=["default"])[0]
    assert warning.id == "avn.W002"
    for field in ("legal_name", "pan", "address", "bank_details", "review"):
        assert field in str(warning.msg)
    out = io.StringIO()
    call_command("check", database=["default"], stdout=out, stderr=out)
    assert "avn.W002" in out.getvalue()

    for field, value in {
        "legal_name": "Real Ltd",
        "gstin": "29AAAAA1111A1Z5",
        "pan": "AAAAA1111A",
        "address": "1 Real Street, Bengaluru 560001",
        "bank_details": "Real bank",
        "requires_professional_review": False,
    }.items():
        setattr(seller, field, value)
    seller.save()
    assert check_seller_details(None, databases=["default"]) == []


def test_warning_check_survives_a_database_without_tables(monkeypatch) -> None:
    with connection.cursor() as cursor:
        cursor.execute("ALTER TABLE checkout_seller RENAME TO checkout_seller_hidden")
    try:
        assert check_seller_details(None, databases=["default"]) == []
    finally:
        with connection.cursor() as cursor:
            cursor.execute("ALTER TABLE checkout_seller_hidden RENAME TO checkout_seller")


def test_financial_year_starts_at_midnight_in_india() -> None:
    """L-46: 00:30 IST on 1 April is still 31 March in UTC."""
    india = datetime(2027, 4, 1, 0, 30, tzinfo=ZoneInfo("Asia/Kolkata"))
    assert get_financial_year(india.astimezone(ZoneInfo("UTC"))) == "2027-28"
    assert get_financial_year(datetime(2027, 3, 31, 23, 59, tzinfo=ZoneInfo("Asia/Kolkata"))) == (
        "2026-27"
    )
