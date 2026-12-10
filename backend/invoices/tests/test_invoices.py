from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

import pytest
from django.contrib.auth.models import Group
from django.db import connections
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_CUSTOMER, ROLE_FINANCE, ensure_rbac_groups
from checkout.models import SellerSettings
from common.testing import make_variant
from invoices.models import CreditNote, Invoice, InvoiceCounter
from invoices.services import (
    get_gst_summary,
    issue_credit_note,
    issue_invoice_for_order,
    next_sequential_number,
)
from orders.models import Order, OrderAddress, OrderLine

pytestmark = pytest.mark.django_db(transaction=True)


def test_100_concurrent_invoice_numbers_are_sequential_and_gap_free() -> None:
    def get_num(_: int) -> str:
        try:
            return next_sequential_number(
                doc_type=InvoiceCounter.DOC_INVOICE, financial_year="2026-27"
            )
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=20) as pool:
        numbers = list(pool.map(get_num, range(100)))

    assert len(set(numbers)) == 100
    expected = {f"AVN-INV/2026-27/{i:06d}" for i in range(1, 101)}
    assert set(numbers) == expected


def test_invoice_tax_split_immutability_credit_note_and_access_control(tmp_path, settings) -> None:
    settings.MEDIA_ROOT = tmp_path
    ensure_rbac_groups()
    SellerSettings.objects.create(state_name="Karnataka", state_code="29")

    owner = User.objects.create_user(
        email="owner2f@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    owner.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    stranger = User.objects.create_user(
        email="stranger2f@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    stranger.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    finance = User.objects.create_user(
        email="fin2f@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    finance.groups.add(Group.objects.get(name=ROLE_FINANCE))

    # Same-state order (Karnataka)
    o_intra = Order.objects.create(
        user_id=owner.pk,
        customer_email=owner.email,
        subtotal_inr=Decimal("1000.00"),
        tax_inr=Decimal("180.00"),
        total_inr=Decimal("1180.00"),
    )
    OrderAddress.objects.create(
        order=o_intra,
        recipient_name="Owner",
        phone="9999999999",
        line1="MG Rd",
        city="Bengaluru",
        state="Karnataka",
        pin_code="560001",
    )
    OrderLine.objects.create(
        order=o_intra,
        variant_id=make_variant("1000.00").pk,
        sku="INV-1",
        name="Filament",
        variant_title="1kg",
        quantity=1,
        unit_price_inr=Decimal("1000.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="3916",
        line_total_inr=Decimal("1000.00"),
    )

    inv = issue_invoice_for_order(order_id=o_intra.pk, buyer_gstin="29ABCDE1234F1Z5")
    assert inv.cgst_inr == Decimal("90.00")
    assert inv.sgst_inr == Decimal("90.00")
    assert inv.igst_inr == Decimal("0.00")
    assert inv.total_inr == Decimal("1180.00")
    assert Path(inv.pdf_path).read_bytes().startswith(b"%PDF-1.4")

    # Immutability checks
    with pytest.raises(PermissionError):
        inv.total_inr = Decimal("1.00")
        inv.save()
    with pytest.raises(PermissionError):
        inv.delete()
    with pytest.raises(PermissionError):
        Invoice.objects.all().update(total_inr=Decimal("1.00"))

    # Stranger cannot download owner's invoice
    s_client = APIClient()
    s_client.force_authenticate(user=stranger)
    assert s_client.get(f"/api/v1/invoices/{inv.pk}/download-link/").status_code == 403
    assert s_client.get("/api/v1/admin/invoices/gst-summary/").status_code == 403

    # Owner gets link and downloads PDF
    o_client = APIClient()
    o_client.force_authenticate(user=owner)
    link_res = o_client.get(f"/api/v1/invoices/{inv.pk}/download-link/")
    assert link_res.status_code == 200
    dl_res = o_client.get(link_res.json()["download_url"])
    assert dl_res.status_code == 200
    assert dl_res["Content-Type"] == "application/pdf"

    # Credit note & GST summary
    cn = issue_credit_note(invoice_id=inv.pk, amount_inr=Decimal("590.00"), reason="Half refund")
    assert cn.cgst_inr == Decimal("45.00")
    assert cn.sgst_inr == Decimal("45.00")
    with pytest.raises(PermissionError):
        CreditNote.objects.all().delete()

    summary = get_gst_summary(financial_year=inv.financial_year)
    assert summary["net_total_inr"] == "590.00"
    assert summary["net_cgst_inr"] == "45.00"
    assert summary["net_sgst_inr"] == "45.00"

    f_client = APIClient()
    f_client.force_authenticate(user=finance)
    assert f_client.get("/api/v1/admin/invoices/gst-summary/").status_code == 200
    csv_res = f_client.get("/api/v1/admin/invoices/export-csv/")
    assert csv_res.status_code == 200
    assert inv.invoice_number.encode() in csv_res.content
