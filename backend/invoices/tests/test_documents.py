"""What the invoice and credit note show (test-key round, 2026-12-29).

The first real documents had no date, product names or buyer address, and "INR 1697 Only" as words.
"""

from __future__ import annotations

import io
from decimal import Decimal
from pathlib import Path

import pytest
from django.utils import timezone
from pypdf import PdfReader

from checkout.sellers import get_default_seller
from invoices.pdf import amount_to_inr_words, render_simple_pdf
from invoices.services import issue_credit_note, issue_invoice_for_order
from shipping.tests.test_shiprocket import _paid_order


def _text(pdf: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)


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


def test_long_documents_wrap_and_continue_on_a_new_page() -> None:
    pdf = render_simple_pdf([f"Line {n} \u2013 caf\u00e9 (x)" for n in range(120)] + ["word " * 60])
    pages = PdfReader(io.BytesIO(pdf)).pages
    assert len(pages) == 3
    text = _text(pdf)
    assert "Line 0 \u2013 caf\u00e9 (x)" in text
    assert "Line 119" in text
    assert text.count("word") == 60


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
    text = _text(Path(invoice.pdf_path).read_bytes())
    for part in (
        f"Invoice Date: {today}",
        "1. PLA Filament - Black",
        "PLA-1",
        "Buyer Address: 4 MG Road, Near Metro, Mysuru, Karnataka 570001",
        amount_to_inr_words(invoice.total_inr),
    ):
        assert part in text

    note = issue_credit_note(
        invoice_id=invoice.pk,
        amount_inr=Decimal("599"),
        reason="Changed mind",
        items=["PLA Filament - Black (PLA-1) x 1"],
    )
    text = _text(Path(note.pdf_path).read_bytes())
    for part in (
        f"CREDIT NOTE: {note.credit_note_number}",
        f"Date: {today}",
        f"Original Invoice: {invoice.invoice_number} of {today}",
        "12 Demo Street, Bengaluru",
        "Buyer Address: 4 MG Road",
        "PLA Filament - Black (PLA-1) x 1",
        "Amount Credited: INR 599.00",
        "Rupees Five Hundred Ninety Nine Only",
        "Reason: Changed mind",
    ):
        assert part in text
