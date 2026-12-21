"""Finance downloads many invoices at once: the stored PDFs in one ZIP, or joined in one PDF."""

from __future__ import annotations

import io
import zipfile
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.urls import reverse
from pypdf import PdfReader

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ensure_rbac_groups
from audit.models import AuditLog
from common.testing import make_order
from invoices import admin as invoices_admin
from invoices.models import Invoice
from invoices.services import issue_invoice_for_order, read_invoice_pdf
from orders.models import OrderLine

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _files(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path


def _invoice() -> Invoice:
    order = make_order("100.00", "0.00")
    OrderLine.objects.create(
        order=order,
        sku="S",
        name="N",
        variant_title="T",
        quantity=1,
        unit_price_inr=Decimal("100.00"),
        gst_rate=Decimal("0.00"),
        hsn_code="3916",
        line_total_inr=Decimal("100.00"),
    )
    return issue_invoice_for_order(order_id=order.pk)


def _finance(client) -> User:
    ensure_rbac_groups()
    user = User.objects.create_user(email="zip@avnnexora.in", password="x", is_staff=True)
    user.groups.add(Group.objects.get(name=ROLE_FINANCE))
    client.force_login(user)
    session = client.session
    session["two_step"] = "done"
    session.save()
    return user


def _download(client, invoices, action="download_pdfs"):
    return client.post(
        reverse("admin:invoices_invoice_changelist"),
        {"action": action, "_selected_action": [i.pk for i in invoices]},
    )


def test_finance_downloads_the_stored_pdfs_in_one_zip(client) -> None:
    invoices = [_invoice(), _invoice()]
    _finance(client)
    response = _download(client, invoices)
    assert response.status_code == 200, response.content[:300]
    assert response["Content-Type"] == "application/zip"
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    names = sorted(archive.namelist())
    assert len(names) == 2 and all(n.endswith(".pdf") for n in names)
    for invoice in invoices:
        stored = read_invoice_pdf(invoice)
        name = next(n for n in names if n.startswith(invoice.invoice_number.replace("/", "-")))
        assert archive.read(name) == stored  # the legal copy, byte for byte
    entry = AuditLog.objects.get(action="invoices_downloaded")
    assert entry.actor_email == "zip@avnnexora.in" and entry.new_values["count"] == 2


def test_too_many_at_once_is_refused(client, monkeypatch) -> None:
    monkeypatch.setattr(invoices_admin, "MAX_PDFS_PER_ZIP", 1)
    invoices = [_invoice(), _invoice()]
    _finance(client)
    response = _download(client, invoices)
    assert response.status_code == 302
    assert not AuditLog.objects.filter(action="invoices_downloaded").exists()


def test_finance_downloads_one_pdf_to_print_in_one_go(client) -> None:
    invoices = [_invoice(), _invoice()]
    _finance(client)
    response = _download(client, invoices, "download_one_pdf")
    assert response.status_code == 200, response.content[:300]
    assert response["Content-Type"] == "application/pdf"
    combined = PdfReader(io.BytesIO(response.content))
    expected = []
    for invoice in sorted(invoices, key=lambda i: i.invoice_number):
        stored = PdfReader(io.BytesIO(read_invoice_pdf(invoice)))
        expected += [page.extract_text() for page in stored.pages]
    assert [p.extract_text() for p in combined.pages] == expected
    assert expected[0].count(sorted(i.invoice_number for i in invoices)[0]) >= 1
    entry = AuditLog.objects.get(action="invoices_downloaded")
    assert entry.new_values["as"] == "pdf" and entry.new_values["count"] == 2


def test_one_pdf_also_refuses_too_many(client, monkeypatch) -> None:
    monkeypatch.setattr(invoices_admin, "MAX_PDFS_PER_ZIP", 1)
    invoices = [_invoice(), _invoice()]
    _finance(client)
    assert _download(client, invoices, "download_one_pdf").status_code == 302
