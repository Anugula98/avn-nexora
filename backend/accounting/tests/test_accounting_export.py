"""P1.5: the files add up to the invoices and credit notes, and only finance gets them."""

from __future__ import annotations

import csv
import io
import zipfile
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from django.conf import settings as django_settings
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum
from django.urls import reverse
from django.utils import timezone

from accounting import files, services
from accounting.files import COLUMNS, REVIEW_NOTE
from accounting.models import AccountingExport
from accounts.models import User
from accounts.rbac import (
    ROLE_CUSTOMER,
    ROLE_FINANCE,
    ROLE_ORDER_MANAGER,
    ROLE_SUPPORT_AGENT,
    ensure_rbac_groups,
)
from audit.models import AuditLog
from checkout.models import Seller
from checkout.sellers import get_default_seller
from invoices.models import CreditNote, Invoice
from invoices.services import issue_credit_note, issue_invoice_for_order
from orders.models import Order, OrderAddress, OrderLine
from payments.models import Payment, ReconciliationMismatch, Refund
from payments.services import (
    apply_refund_status,
    initiate_payment,
    issue_refund,
    mark_payment_captured,
)

pytestmark = pytest.mark.django_db
INDIA = ZoneInfo("Asia/Kolkata")
D = Decimal


@pytest.fixture(autouse=True)
def _media(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def at(monkeypatch):
    """at(day, hour, minute): make it that moment in November 2026, Indian time."""

    def move(day: int, hour: int = 12, minute: int = 0, month: int = 11) -> None:
        moment = datetime(2026, month, day, hour, minute, tzinfo=INDIA)
        monkeypatch.setattr(timezone, "now", lambda: moment)

    return move


def _user(*roles: str, **extra) -> User:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email=f"u{User.objects.count()}@avnnexora.in",
        password="x-Acct-Pass-2026",
        is_staff=True,
        **extra,
    )
    user.groups.add(*Group.objects.filter(name__in=roles))
    return user


def _paid(
    number: str,
    lines: list[tuple[str, str]],
    *,
    state: str = "Karnataka",
    discount: str = "0.00",
    shipping: str = "0.00",
    seller: Seller | None = None,
    name: str = "Buyer",
) -> tuple[Invoice, Payment]:
    """A paid and invoiced order with (line total, GST rate) lines."""
    order = Order(order_number=number, customer_email="b@avnnexora.in", discount_inr=D(discount))
    order.subtotal_inr = sum((D(total) for total, _ in lines), D(0))
    order.shipping_inr = D(shipping)
    order.total_inr = order.subtotal_inr - D(discount) + D(shipping)
    if seller:
        order.seller = seller
    order.save()
    OrderAddress.objects.create(
        order=order,
        recipient_name=name,
        phone="9999999999",
        line1="MG Rd",
        city="City",
        state=state,
        pin_code="560001",
    )
    for total, rate in lines:
        OrderLine.objects.create(
            order=order,
            sku=f"S{rate}",
            name="Part",
            quantity=1,
            unit_price_inr=D(total),
            gst_rate=D(rate),
            line_total_inr=D(total),
        )
    payment = initiate_payment(order=order)
    payment = mark_payment_captured(
        provider_order_id=payment.provider_order_id, provider_payment_id=f"pay_{number}"
    )
    return issue_invoice_for_order(order_id=order.pk), payment


def _export(user: User, seller: Seller | None = None, **dates) -> AccountingExport:
    return AccountingExport(
        seller=seller or get_default_seller(),
        date_from=dates.get("date_from", date(2026, 11, 1)),
        date_to=dates.get("date_to", date(2026, 11, 30)),
        requested_by=user,
    )


def _read(content: bytes) -> dict[str, list[dict[str, str]]]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        return {
            Path(name).stem: list(
                csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig"), newline=""))
            )
            for name in archive.namelist()
            if name.endswith(".csv")
        }


def _month(at) -> None:
    """November 2026, with neighbours on both sides of it that must stay out."""
    at(31, 23, 59, month=10)
    _paid("OCT", [("100.00", "18.00")])
    at(1, 0, 0)  # still 31 October in UTC
    first, _ = _paid("A", [("333.33", "18.00"), ("333.33", "12.00"), ("333.34", "5.00")],
                     discount="100.01", shipping="99.00", name="=1+1 Śrī")
    at(10)
    other, payment = _paid("B", [("999.99", "18.00")], state="maharashtra")
    at(15)
    issue_refund(order_id=other.order_id, amount_inr=D("500.00"), idempotency_key="b")
    issue_credit_note(invoice_id=other.pk, amount_inr=D("500.00"), reason="Partial return")
    issue_credit_note(invoice_id=first.pk, amount_inr=D("77.77"), reason="Goodwill")
    failed = issue_refund(order_id=other.order_id, amount_inr=D("10.00"), idempotency_key="f")
    Refund.objects.filter(pk=failed.pk).update(status=Refund.STATUS_PENDING)
    assert apply_refund_status(provider_refund_id=failed.provider_refund_id, status="failed")
    at(30, 23, 59)
    _paid("C", [("50.00", "0.00")], state="27")
    at(1, 0, 0, month=12)
    _paid("DEC", [("100.00", "18.00")])
    second = Seller.objects.create(
        legal_name="Second", invoice_prefix="S2", credit_note_prefix="C2"
    )
    at(20)
    _paid("OTHER", [("100.00", "18.00")], seller=second)
    at(5, month=12)


@pytest.mark.exact_money
def test_totals_match_the_invoices_and_credit_notes_to_the_paisa(at) -> None:
    _month(at)
    data = _read(files.build_zip(_export(_user(ROLE_FINANCE))))
    total = {name: rows[-1] for name, rows in data.items()}
    assert {row[next(iter(row))] for row in total.values()} == {"TOTAL"}
    assert list(data) == list(COLUMNS)
    for name, rows in data.items():
        assert list(rows[0]) == list(COLUMNS[name])

    sales = data["sales_register"]
    assert [r["order_number"] for r in sales[:-1]] == ["A", "B", "C"]
    assert sales[0]["invoice_date"] == "2026-11-01"
    expected = Invoice.objects.filter(order__order_number__in="ABC").aggregate(
        total=Sum("total_inr"), tax=Sum("tax_inr"), ship=Sum("shipping_inr"), igst=Sum("igst_inr")
    )
    credited = CreditNote.objects.aggregate(
        total=Sum("amount_inr"), tax=Sum("tax_inr"), igst=Sum("igst_inr")
    )
    assert D(total["sales_register"]["total_inr"]) == expected["total"]
    assert D(total["sales_register"]["tax_inr"]) == expected["tax"]
    assert D(total["shipping_charges"]["shipping_inr"]) == expected["ship"] == D("99.00")
    assert D(total["credit_notes"]["total_inr"]) == credited["total"] == D("577.77")
    assert D(total["credit_notes"]["tax_inr"]) == credited["tax"]
    assert D(total["gst_summary"]["total_inr"]) == expected["total"] - credited["total"]
    assert D(total["gst_summary"]["igst_inr"]) == expected["igst"] - credited["igst"]

    for rows, columns in ((data[n], COLUMNS[n]) for n in COLUMNS):  # the last row is the sum
        for column in (c for c in columns if c.endswith("_inr")):
            assert D(rows[-1][column]) == sum((D(r[column]) for r in rows[:-1]), D(0))


@pytest.mark.exact_money
def test_gst_summary_is_by_rate_and_place_of_supply(at) -> None:
    _month(at)
    rows = _read(files.build_zip(_export(_user(ROLE_FINANCE))))["gst_summary"][:-1]
    found = {
        (r["document_type"], r["place_of_supply"], r["gst_rate"]): (
            r["taxable_inr"], r["cgst_inr"], r["sgst_inr"], r["igst_inr"]
        )
        for r in rows
    }
    here, there = "29-Karnataka", "27-Maharashtra"
    # 100.01 off 1000.00 is 33.34 a line, one paisa too much in total.
    assert found["invoice", here, "18.00"] == ("332.99", "29.97", "29.97", "0.00")
    assert found["invoice", here, "12.00"] == ("332.99", "19.98", "19.98", "0.00")
    assert found["invoice", here, "5.00"] == ("333.00", "8.33", "8.32", "0.00")
    assert found["invoice", here, "rounding"] == ("0.01", "0.00", "0.00", "0.00")
    assert ("invoice", here, "shipping") not in found  # delivery has the rates of the goods
    # "maharashtra" and "27" are one place.
    assert found["invoice", there, "18.00"] == ("999.99", "0.00", "0.00", "180.00")
    assert found["invoice", there, "0.00"] == ("50.00", "0.00", "0.00", "0.00")
    note = CreditNote.objects.get(amount_inr=D("500.00"))
    assert found["credit_note", there, "18.00"] == (
        str(note.tax_inr - 500), "0.00", "0.00", str(-note.igst_inr)
    )


@pytest.mark.exact_money
def test_payments_refunds_and_gateway_reconciliation(at) -> None:
    _month(at)
    ReconciliationMismatch.objects.create(
        payment=Payment.objects.get(order__order_number="A"),
        local_status="captured",
        provider_status="refunded",
        local_amount_paise=100,
        provider_amount_paise=12345,
    )
    data = _read(files.build_zip(_export(_user(ROLE_FINANCE))))
    assert [p["provider_payment_id"] for p in data["payments"][:-1]] == ["pay_A", "pay_B", "pay_C"]
    assert [(r["status"], r["refunded_inr"]) for r in data["refunds"][:-1]] == [
        ("processed", "500.00"),
        ("failed", "0.00"),
    ]
    rows = {r["order_number"]: r for r in data["gateway_reconciliation"]}
    assert rows["A"]["open_gateway_issues"] == "refunded (ours 1.00, gateway 123.45)"
    assert "refund_failed (ours 10.00, gateway 0.00)" in rows["B"]["open_gateway_issues"]
    assert rows["C"]["difference_inr"] == "0.00"
    for row in rows.values():
        assert D(row["difference_inr"]) == D(row["net_received_inr"]) - D(row["net_invoiced_inr"])


def test_a_payment_counts_on_the_day_the_money_arrived(at) -> None:
    at(30, 23, 50, month=10)
    order = Order.objects.create(
        order_number="LATE", customer_email="b@avnnexora.in", subtotal_inr=1, total_inr=1
    )
    payment = initiate_payment(order=order)
    at(1, 0, 5)
    Payment.objects.filter(pk=payment.pk).update(created_at=timezone.now() - timedelta(minutes=10))
    OrderAddress.objects.create(
        order=order, recipient_name="B", phone="9", line1="x", city="y", state="Karnataka",
        pin_code="560001",
    )
    mark_payment_captured(
        provider_order_id=payment.provider_order_id, provider_payment_id="pay_late"
    )
    at(5)
    export = _export(_user(ROLE_FINANCE), date_to=date(2026, 11, 2))
    assert _read(files.build_zip(export))["payments"][0]["payment_date"] == "2026-11-01"


@pytest.mark.exact_money
def test_text_from_customers_cannot_run_as_a_formula_and_unicode_survives(at) -> None:
    _month(at)
    content = files.build_zip(_export(_user(ROLE_FINANCE)))
    assert _read(content)["sales_register"][0]["buyer_name"] == "'=1+1 Śrī"


@pytest.mark.exact_money
def test_files_that_disagree_are_not_handed_out(at, monkeypatch) -> None:
    _month(at)
    monkeypatch.setattr(files, "_by_rate", lambda invoice: {"18.00": [D(1)] * 4})
    with pytest.raises(files.TotalsMismatchError, match="GST summary"):
        files.build_zip(_export(_user(ROLE_FINANCE)))


def test_an_empty_range_gives_empty_files_with_zero_totals() -> None:
    data = _read(files.build_zip(_export(_user(ROLE_FINANCE), date_to=date(2026, 11, 1))))
    assert all(len(rows) == 1 for rows in data.values())
    assert data["sales_register"][0]["total_inr"] == "0.00"


def test_columns_are_documented_and_marked_for_review() -> None:
    doc = (Path(django_settings.BASE_DIR).parent / "docs" / "ACCOUNTING_EXPORT.md").read_text(
        encoding="utf-8"
    )
    with zipfile.ZipFile(io.BytesIO(files.build_zip(_export(_user(ROLE_FINANCE))))) as archive:
        readme = archive.read("README.txt").decode()
    for text in (doc, readme):
        assert REVIEW_NOTE in text
    for name, columns in COLUMNS.items():
        section = doc.split(f"## {name}.csv")[1].split("\n## ")[0]
        assert [line.split("`")[1] for line in section.splitlines() if line.startswith("| `")] == [
            *columns
        ]


# --- who, how long, and the trail ---------------------------------------------------------------

ADD = "admin:accounting_accountingexport_add"
LIST = "admin:accounting_accountingexport_changelist"


def _actions() -> list[str]:
    rows = AuditLog.objects.filter(model_name="accounting.AccountingExport").order_by("id")
    return list(rows.values_list("action", flat=True))


def _request(client, django_capture_on_commit_callbacks) -> AccountingExport:
    today = timezone.localdate()
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            reverse(ADD),
            {"seller": get_default_seller().pk, "date_from": str(today), "date_to": str(today)},
        )
    assert response.status_code == 302, response.context["errors"]
    return AccountingExport.objects.get()


def test_finance_requests_and_downloads_in_admin(client, django_capture_on_commit_callbacks):
    user = _user(ROLE_FINANCE)
    client.force_login(user)
    export = _request(client, django_capture_on_commit_callbacks)
    assert (export.status, export.requested_by) == ("ready", user)
    assert client.get(reverse(LIST)).status_code == 200
    page = client.get(reverse("admin:accounting_accountingexport_change", args=[export.pk]))
    link = reverse("admin:accounting_accountingexport_link", args=[export.pk])
    assert link in page.content.decode() and REVIEW_NOTE in page.content.decode()
    response = client.get(link, follow=True)
    assert response.status_code == 200 and "no-store" in response["Cache-Control"]
    assert set(_read(response.content)) == set(COLUMNS)
    assert _actions() == [
        "request_accounting_export",
        "build_accounting_export",
        "download_accounting_export",
    ]
    assert AuditLog.objects.filter(action="download_accounting_export", actor=user).exists()


@pytest.mark.parametrize("role", [ROLE_CUSTOMER, ROLE_ORDER_MANAGER, ROLE_SUPPORT_AGENT])
def test_other_roles_cannot_request_or_download(client, role) -> None:
    finance, other = _user(ROLE_FINANCE), _user(role)
    export = services.request_export(
        _export(finance, date_from=timezone.localdate(), date_to=timezone.localdate()), user=finance
    )
    services.build_export(str(export.pk))
    token = services.make_link_token(export, user=finance)
    client.force_login(other)
    download = reverse("admin:accounting_accountingexport_download") + f"?token={token}"
    for url in (
        reverse(LIST),
        reverse(ADD),
        reverse("admin:accounting_accountingexport_change", args=[export.pk]),
        reverse("admin:accounting_accountingexport_link", args=[export.pk]),
        download,
    ):
        assert client.get(url).status_code == 403, url
    with pytest.raises(PermissionDenied):
        services.request_export(_export(other), user=other)
    assert "download_accounting_export" not in _actions()
    client.logout()
    assert client.get(download).status_code == 302  # to the sign-in page


def _ready(user: User) -> AccountingExport:
    today = timezone.localdate()
    export = services.request_export(_export(user, date_from=today, date_to=today), user=user)
    services.build_export(str(export.pk))
    export.refresh_from_db()
    return export


def test_a_link_expires_and_works_only_for_its_user(client, monkeypatch) -> None:
    user, colleague = _user(ROLE_FINANCE), _user(ROLE_FINANCE)
    export = _ready(user)
    token = services.make_link_token(export, user=user)
    assert services.open_link(token, user=user) == export
    with pytest.raises(PermissionDenied):
        services.open_link(token, user=colleague)
    with pytest.raises(PermissionDenied):
        services.open_link(token[:-1] + ("A" if token[-1] != "A" else "B"), user=user)

    monkeypatch.setattr(services, "LINK_SECONDS", -1)  # as if the time had passed
    with pytest.raises(PermissionDenied, match="expired"):
        services.open_link(token, user=user)


def test_losing_the_finance_role_stops_a_link_that_is_still_valid() -> None:
    user = _user(ROLE_FINANCE)
    token = services.make_link_token(_ready(user), user=user)
    user.groups.clear()
    with pytest.raises(PermissionDenied):
        services.open_link(token, user=User.objects.get(pk=user.pk))


def test_old_files_are_refused_and_then_emptied() -> None:
    user = _user(ROLE_FINANCE)
    old = _ready(user)
    token = services.make_link_token(old, user=user)
    AccountingExport.objects.filter(pk=old.pk).update(expires_at=timezone.now())
    with pytest.raises(PermissionDenied, match="not available"):
        services.open_link(token, user=user)
    new = _ready(user)
    old.refresh_from_db()
    assert old.content is None and new.content


def test_building_twice_changes_nothing() -> None:
    export = _ready(_user(ROLE_FINANCE))
    services.build_export(str(export.pk))
    assert _actions().count("build_accounting_export") == 1


def test_a_failed_build_is_shown_and_audited(monkeypatch, django_capture_on_commit_callbacks):
    def broken(export):
        raise files.TotalsMismatchError("off by a paisa")

    monkeypatch.setattr(services, "build_zip", broken)
    user, today = _user(ROLE_FINANCE), timezone.localdate()
    with django_capture_on_commit_callbacks(execute=True):
        export = services.request_export(
            _export(user, date_from=today, date_to=today), user=user
        )
    export.refresh_from_db()
    assert export.status == "failed" and export.content is None
    assert _actions() == ["request_accounting_export", "fail_accounting_export"]


@pytest.mark.parametrize(
    ("days_back", "length", "message"),
    [(1, -1, "before the start"), (1, 5, "future"), (400, 366, "at most")],
)
def test_wrong_dates_are_refused(days_back, length, message) -> None:
    user = _user(ROLE_FINANCE)
    start = timezone.localdate() - timedelta(days=days_back)
    export = _export(user, date_from=start, date_to=start + timedelta(days=length))
    with pytest.raises(ValidationError, match=message):
        services.request_export(export, user=user)
    assert not AccountingExport.objects.exists() and not _actions()
