"""What the invoice and credit note show (test-key round, 2026-12-29).

The first real documents had no date, product names or buyer address, and "INR 1697 Only" as words.
"""

from __future__ import annotations

import io
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from django.utils import timezone
from PIL import Image
from pypdf import PdfReader

from checkout.models import SellerSignature
from checkout.sellers import get_default_seller
from checkout.signature import prepare_signature
from common.testing import pdf_text
from invoices.pdf import Column, Document, amount_to_inr_words, render_document
from invoices.services import issue_credit_note, issue_invoice_for_order
from shipping.tests.test_shiprocket import _paid_order


@pytest.mark.parametrize(
    ("amount", "words"),
    [
        ("0", "Rupees Zero Only"),
        ("1697.00", "Rupees One Thousand Six Hundred Ninety Seven Only"),
        ("20.05", "Rupees Twenty and Five Paise Only"),
        ("100000", "Rupees One Lakh Only"),
        ("12345678.90", "Rupees One Crore Twenty Three Lakh Forty Five Thousand Six Hundred "
                        "Seventy Eight and Ninety Paise Only"),
    ],
)  # fmt: skip
def test_amount_in_words(amount: str, words: str) -> None:
    assert amount_to_inr_words(Decimal(amount)) == words


def _document(**changes: Any) -> Document:
    values: dict[str, Any] = {
        "title": "INVOICE",
        "number": "INV/26-27/000001",
        "facts": [("Order", "AVN-1")],
        "seller_name": "Demo Shop",
        "seller_lines": ["12 Demo Street"],
        "parties": [("Billed to", ["Asha", "4 MG Road"])],
        "columns": [Column("No.", 30), Column("Description", 469)],
        "rows": [["1", "Spool\nSKU 1"]],
        "totals": [("Subtotal", "1.00")],
        "total": ("Total (INR)", "1.00"),
    }
    return Document(**{**values, **changes})


def test_a_long_document_continues_with_its_table_head_and_page_numbers() -> None:
    rows = [[str(n), f"Spool {n} \u2013 caf\u00e9\nSKU {n}"] for n in range(1, 61)]
    text = pdf_text(render_document(_document(rows=rows)))
    assert "Page 1 of 4" in text and "Page 4 of 4" in text
    assert text.count("Description") == 4
    assert all(f"Spool {n} \u2013 caf\u00e9" in text for n in range(1, 61))
    assert "Page" not in pdf_text(render_document(_document()))  # a single page has no number


def test_long_words_and_other_scripts_do_not_break_the_document() -> None:
    word = "x" * 300
    names = ["\u0b85\u0b9a\u0bcb\u0b95\u0bcd", word]
    text = pdf_text(render_document(_document(parties=[("Billed to", names)])))
    assert "?" in text  # Helvetica has no Tamil letters
    assert text.count("x") >= 300
    assert render_document(_document()) == render_document(_document())


@pytest.mark.django_db
def test_invoice_and_credit_note_name_the_day_the_products_and_the_buyer(
    tmp_path: Path, settings
) -> None:
    settings.PRIVATE_STORAGE_ROOT = tmp_path
    seller = get_default_seller()
    seller.address = "12 Demo Street\nBengaluru"
    seller.contact_email = "shop@demo.avnnexora.invalid"
    seller.save()
    invoice = issue_invoice_for_order(order_id=_paid_order().pk)
    today = f"{timezone.localdate():%d %B %Y}"
    text = pdf_text(Path(invoice.pdf_path).read_bytes())
    for part in (
        "Invoice date",
        today,
        "PLA Filament - Black",
        "SKU PLA-1",
        "1,000.00",  # the price of one
        "1,900.00",  # two of them, less the discount of 100
        "12 Demo Street, Bengaluru",
        "4 MG Road",
        "Near Metro",
        "Mysuru Karnataka 570001",
        amount_to_inr_words(invoice.total_inr),
    ):
        assert part in text

    note = issue_credit_note(
        invoice_id=invoice.pk,
        amount_inr=Decimal("599"),
        reason="Changed mind",
        items=["PLA Filament - Black (PLA-1) x 1"],
    )
    text = pdf_text(Path(note.pdf_path).read_bytes())
    for part in (
        "CREDIT NOTE",
        note.credit_note_number,
        today,
        invoice.invoice_number,
        "12 Demo Street, Bengaluru",
        "4 MG Road",
        "PLA Filament - Black (PLA-1) x 1",
        "599.00",
        "Rupees Five Hundred Ninety Nine Only",
        "Changed mind",
    ):
        assert part in text


@pytest.mark.django_db
def test_documents_show_the_company_name_and_the_signature(tmp_path: Path, settings) -> None:
    settings.PRIVATE_STORAGE_ROOT = tmp_path
    out = io.BytesIO()
    Image.new("RGB", (300, 90), "#101840").save(out, format="PNG")
    signature = SellerSignature.objects.create(image=prepare_signature(out.getvalue()))
    seller = get_default_seller()
    seller.legal_name, seller.trade_name, seller.signature = "Asha Rao", "Demo Prints", signature
    seller.save()
    invoice = issue_invoice_for_order(order_id=_paid_order().pk)
    note = issue_credit_note(invoice_id=invoice.pk, amount_inr=Decimal("599"), reason="Broken")
    for path in (invoice.pdf_path, note.pdf_path):
        content = Path(path).read_bytes()
        text = pdf_text(content)
        assert "Demo Prints" in text and "Demo Prints (" not in text
        assert "Legal name: Asha Rao" in text  # the law asks for the seller's name
        assert "For Demo Prints" in text and "Authorised signatory" in text
        assert len(PdfReader(io.BytesIO(content)).pages[0].images) == 1

    seller.signature = None
    seller.save()
    unsigned = issue_credit_note(invoice_id=invoice.pk, amount_inr=Decimal("1"), reason="Broken")
    assert "Authorised signatory" not in pdf_text(Path(unsigned.pdf_path).read_bytes())
