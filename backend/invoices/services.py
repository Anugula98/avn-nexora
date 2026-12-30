from __future__ import annotations

import csv
import io
import logging
import threading
from collections.abc import Sequence
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path, PureWindowsPath
from typing import TYPE_CHECKING, Any

from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from checkout.models import Seller
from checkout.sellers import get_default_seller, seller_snapshot, signature_image
from checkout.tax import (
    TaxBreakdown,
    TaxLineInput,
    calculate_gst_for_lines,
    delivery_by_rate,
)
from events.models import EventType
from events.services import emit
from invoices.models import CreditNote, Invoice, InvoiceCounter
from invoices.pdf import LEFT, RIGHT, Column, Document, amount_to_inr_words, render_document
from notifications.design import rupees
from orders.services import get_order_snapshot_for_invoice
from tax.states import GST_STATES, state_key

if TYPE_CHECKING:
    from orders.models import Order

PAISA = Decimal("0.01")
DOWNLOAD_SALT = "invoices.download"
DOWNLOAD_MAX_AGE_SECONDS = 300

logger = logging.getLogger(__name__)
_sqlite_counter_lock = threading.Lock()


def get_financial_year(dt: datetime | None = None) -> str:
    """Return Indian financial year string (April–March), e.g., '2026-27'."""
    d = timezone.localtime(dt)  # India's date, not UTC's: the year starts at midnight IST
    if d.month >= 4:
        return f"{d.year}-{(d.year + 1) % 100:02d}"
    return f"{d.year - 1}-{d.year % 100:02d}"


def next_sequential_number(
    *, doc_type: str, financial_year: str | None = None, seller: Seller | None = None
) -> str:
    """Generate gap-free sequential invoice or credit note number under concurrency.

    Each seller has its own series per financial year. The prefix is fixed when a series starts.
    Numbers have at most 16 characters (GST rules 46 and 53), such as INV/26-27/000001. A series
    that started with a longer prefix keeps its old format until the year ends.
    """
    fy = financial_year or get_financial_year()
    seller = seller or get_default_seller()
    prefix = (
        seller.invoice_prefix
        if doc_type == InvoiceCounter.DOC_INVOICE
        else seller.credit_note_prefix
    )

    def _do_next() -> str:
        with transaction.atomic():
            counter, _ = InvoiceCounter.objects.select_for_update().get_or_create(
                seller=seller,
                financial_year=fy,
                doc_type=doc_type,
                defaults={"prefix": prefix, "last_number": 0},
            )
            counter.last_number += 1
            counter.save(update_fields=["last_number"])
            year = fy if len(counter.prefix) > 3 else fy[2:]
            return f"{counter.prefix}/{year}/{counter.last_number:06d}"

    if connection.vendor == "sqlite":
        with _sqlite_counter_lock:
            return _do_next()
    return _do_next()


def _private_pdf_path(number: str) -> Path:
    """On this server: not in MEDIA_ROOT, which /media/ serves, nor on Cloudinary."""
    return Path(settings.PRIVATE_STORAGE_ROOT) / "invoices" / f"{number.replace('/', '_')}.pdf"


def _write_private_pdf(path: Path, pdf_bytes: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pdf_bytes)


def _seller_name(seller: dict[str, Any]) -> str:
    """The company name first, with the legal name an invoice must carry."""
    legal, company = str(seller["legal_name"]), str(seller.get("trade_name") or "")
    # Invoices from before the seller had contact details keep their old text.
    if "contact_email" not in seller or company in ("", legal):
        return legal
    return f"{company} ({legal})"


def _seller_tax_number(seller: dict[str, Any]) -> str:
    """The GSTIN; the PAN while the seller is not registered for GST."""
    if seller["gstin"]:
        return f"GSTIN: {seller['gstin']}"
    pan = f"PAN: {seller['pan']}, " if seller.get("pan") else ""
    return f"{pan}not registered for GST"


def _one_line(address: object) -> str:
    return ", ".join(p.strip(" ,") for p in str(address or "").splitlines() if p.strip(" ,"))


def _seller_contact(seller: dict[str, Any]) -> str:
    return " | ".join(
        str(seller[key]) for key in ("contact_email", "contact_phone") if seller.get(key)
    )


def _company_name(seller: dict[str, Any]) -> str:
    return str(seller.get("trade_name") or seller["legal_name"])


def _seller_owner(seller: dict[str, Any]) -> str:
    """The legal seller, when the company has another name.

    An invoice shows both names in the same size (E-Commerce Rules 2020, rule 4(14), from
    1 January 2027).
    """
    legal = str(seller["legal_name"])
    return legal if legal != _company_name(seller) else ""


def _seller_lines(seller: dict[str, Any]) -> list[str]:
    # Invoices from before the seller had contact details keep their old text.
    address = _one_line(seller["address"]) if "contact_email" in seller else ""
    lines = [address, _seller_tax_number(seller), _seller_contact(seller)]
    return [line for line in lines if line]


def place_of_supply(raw: str) -> str:
    """ "29-Karnataka" for every way the state was written: rule 46 asks for name and code."""
    key = state_key(raw)
    for code, name in GST_STATES.items():
        if name.lower() == key:
            return f"{code}-{name}"
    return raw


def taxed_delivery(invoice: Invoice) -> dict[Decimal, Decimal]:
    """The delivery charge by GST rate; empty when no GST was charged on it."""
    goods = [
        (Decimal(line["taxable_value_inr"]), Decimal(line["gst_rate"]))
        for line in invoice.lines_snapshot
    ]
    on_goods = sum(
        ((value * rate / 100).quantize(PAISA, ROUND_HALF_UP) for value, rate in goods),
        Decimal("0.00"),
    )
    if not invoice.shipping_inr or invoice.tax_inr <= on_goods + PAISA:
        return {}  # PAISA: a discount split over lines can be that much off
    return delivery_by_rate(invoice.shipping_inr, goods)


def _delivery_label(invoice: Invoice) -> str:
    rates = [f"{rate.normalize():f}%" for rate in taxed_delivery(invoice)]
    return f"Delivery (GST {' and '.join(rates)})" if rates else "Delivery"


def _parties(invoice: Invoice) -> list[tuple[str, list[str]]]:
    buyer = invoice.buyer_snapshot
    city = " ".join(str(buyer[key]) for key in ("city", "state", "pin_code") if buyer.get(key))
    address = [str(buyer[key]).strip() for key in ("line1", "line2") if buyer.get(key)] + [city]
    gstin = f"GSTIN: {invoice.buyer_gstin}" if invoice.buyer_gstin else "GSTIN: Unregistered"
    return [
        ("Billed to", [buyer["recipient_name"], *address, invoice.customer_email, gstin]),
        (
            "Ship to",
            [
                buyer["recipient_name"],
                *address,
                f"Place of supply: {place_of_supply(invoice.place_of_supply)}",
            ],
        ),
    ]


def _date(moment: datetime) -> str:
    return f"{timezone.localtime(moment):%d %B %Y}"


def _amount(value: object) -> str:
    """As people write it in India: 1,23,456.00. The headings say that it is in rupees."""
    return rupees(value).replace("\u20b9", "")


def _item_name(name: object, variant: object) -> str:
    return " - ".join(str(part) for part in (name, variant) if part)


def _gst_rows(document: Invoice | CreditNote) -> list[tuple[str, str]]:
    """CGST and SGST within the seller's state, IGST to another state."""
    if document.igst_inr:
        return [("IGST", _amount(document.igst_inr))]
    return [("CGST", _amount(document.cgst_inr)), ("SGST", _amount(document.sgst_inr))]


def render_invoice_pdf(invoice: Invoice, *, order_number: str) -> bytes:
    """The invoice as a PDF, from the stored record only, so it can be made again unchanged."""
    seller = invoice.seller_snapshot
    # An order taken before the seller gave up its GSTIN still shows the GST that was paid.
    with_gst = bool(seller["gstin"]) or invoice.tax_inr > 0
    with_discount = invoice.discount_inr > 0
    columns = [
        Column("Quantity", 56, right=True),
        Column("Unit price (INR)", 88, right=True),
        *([Column("Discount", 60, right=True)] if with_discount else []),
        *([Column("GST", 48, right=True)] if with_gst else []),
        Column("Taxable (INR)" if with_gst else "Amount (INR)", 84, right=True),
    ]
    free = RIGHT - LEFT - 30 - sum(column.width for column in columns)
    rows = []
    for number, line in enumerate(invoice.lines_snapshot, start=1):
        # Invoices from before 2026-12-29 did not keep the price and discount of a line.
        price, discount = line.get("unit_price_inr"), line.get("discount_inr")
        rows.append(
            [
                str(number),
                f"{_item_name(line['name'], line.get('variant'))}\n"
                f"SKU {line['sku']} | HSN {line['hsn_code']}",
                str(line["quantity"]),
                _amount(price) if price else "-",
                *([_amount(discount) if discount else "-"] if with_discount else []),
                *([f"{line['gst_rate']}%"] if with_gst else []),
                _amount(line["taxable_value_inr"]),
            ]
        )
    return render_document(
        Document(
            title="TAX INVOICE" if with_gst else "INVOICE",
            number=invoice.invoice_number,
            facts=[
                ("Invoice date", _date(invoice.issued_at)),
                ("Order", order_number),
                ("Financial year", invoice.financial_year),
                *([("Reverse charge", "No")] if with_gst else []),
            ],
            seller_name=_company_name(seller),
            seller_owner=_seller_owner(seller),
            seller_lines=_seller_lines(seller),
            parties=_parties(invoice),
            columns=[Column("No.", 30), Column("Description", free), *columns],
            rows=rows,
            totals=[
                ("Subtotal", _amount(invoice.subtotal_inr - invoice.discount_inr)),
                (_delivery_label(invoice), _amount(invoice.shipping_inr)),
                *(_gst_rows(invoice) if with_gst else []),
            ],
            total=("Total (INR)", _amount(invoice.total_inr)),
            notes=[
                ("Total in words", invoice.total_in_words),
                *([("Notes", seller["invoice_footer"])] if seller["invoice_footer"] else []),
            ],
            thanks="Thank you for your order",
            contact=_seller_contact(seller),
            signature=signature_image(seller.get("signature_id")),
            signed_by=_company_name(seller),
        )
    )


def read_invoice_pdf(invoice: Invoice) -> bytes:
    """The stored PDF, or the same one rebuilt when its file is gone (hosts may wipe the disk).

    Raises FileNotFoundError when an old record lacks the data to rebuild it.
    """
    # After a restore on another server the record still has the old server's folder.
    name = PureWindowsPath(invoice.pdf_path).name  # splits on both kinds of slash
    restored = Path(settings.PRIVATE_STORAGE_ROOT) / "invoices" / name
    if name and restored.is_file():
        return restored.read_bytes()
    try:
        return Path(invoice.pdf_path).read_bytes()
    except (FileNotFoundError, IsADirectoryError, PermissionError) as exc:
        # An empty path is the current folder: "permission denied" on Windows.
        if isinstance(exc, PermissionError) and invoice.pdf_path:
            raise
        try:
            return render_invoice_pdf(invoice, order_number=invoice.order.order_number)
        except KeyError as missing:
            raise FileNotFoundError("The invoice file is missing.") from missing


@transaction.atomic
def issue_invoice_for_order(
    *,
    order_id: int,
    buyer_gstin: str = "",
) -> Invoice:
    """Idempotently issue an immutable GST invoice PDF for a paid order.

    One transaction: if the invoice is not saved, its number is given back (no gaps). The order
    lock makes a second caller wait and then return the first caller's invoice.

    Without ``buyer_gstin``, an order made from a company purchase order gets the company's GSTIN,
    whichever path issues it: payment, catch-up job, invoice list or bank payment (PROD-115).
    """
    from orders.models import Order

    existing = Invoice.objects.filter(order_id=order_id).first()
    if existing is not None:
        return existing
    order = Order.objects.select_for_update(of=("self",)).select_related("seller").get(pk=order_id)
    existing = Invoice.objects.filter(order_id=order_id).first()
    if existing is not None:
        return existing

    if not buyer_gstin:
        from b2b.services import get_company_gstin_for_order

        buyer_gstin = get_company_gstin_for_order(order_id)
    order_data = get_order_snapshot_for_invoice(order_id)
    seller = seller_snapshot(order.seller)
    buyer_state = str(order_data["address"].get("state", seller["state_name"]))
    fy = get_financial_year()

    raw_lines = order_data["lines"]
    subtotal = Decimal(str(order_data["subtotal_inr"]))
    discount = Decimal(str(order_data["discount_inr"]))
    shipping = Decimal(str(order_data["shipping_inr"]))

    tax_inputs: list[TaxLineInput] = []
    for line in raw_lines:
        lt = Decimal(str(line["line_total_inr"]))
        line_disc = (
            (discount * lt / subtotal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if subtotal > 0 and discount > 0
            else Decimal("0.00")
        )
        tax_inputs.append(
            TaxLineInput(
                variant_id=0,
                line_total_inr=lt,
                discount_inr=line_disc,
                gst_rate=Decimal(str(line["gst_rate"])),
            )
        )

    def gst(on_delivery: Decimal) -> TaxBreakdown:
        return calculate_gst_for_lines(
            lines=tax_inputs,
            seller_state=str(seller["state_code"]),
            buyer_state=buyer_state,
            shipping_inr=on_delivery,
        )

    tax_breakdown = gst(shipping)
    paid = Decimal(str(order_data["tax_inr"]))
    if shipping and tax_breakdown.total_tax_inr != paid:
        # An order from before delivery was taxed: invoice what the customer paid.
        goods_only = gst(Decimal("0.00"))
        if goods_only.total_tax_inr == paid:
            tax_breakdown = goods_only
    computed_total = subtotal - discount + tax_breakdown.total_tax_inr + shipping

    inv_number = next_sequential_number(
        doc_type=InvoiceCounter.DOC_INVOICE, financial_year=fy, seller=order.seller
    )
    words = amount_to_inr_words(computed_total)

    lines_snapshot: list[dict[str, Any]] = []
    for idx, line in enumerate(raw_lines):
        lt = Decimal(str(line["line_total_inr"]))
        line_disc = tax_inputs[idx].discount_inr
        taxable = lt - line_disc
        rate = Decimal(str(line["gst_rate"]))
        lines_snapshot.append(
            {
                "sku": line["sku"],
                "name": line["name"],
                "variant": line["variant_title"],
                "hsn_code": line["hsn_code"],
                "quantity": line["quantity"],
                "unit_price_inr": str(line["unit_price_inr"]),
                "discount_inr": str(line_disc),
                "taxable_value_inr": str(taxable),
                "gst_rate": str(rate),
            }
        )

    fields: dict[str, Any] = {
        "invoice_number": inv_number,
        "financial_year": fy,
        "order_id": order_id,
        "user_id": order_data["user_id"],
        "customer_email": order_data["customer_email"],
        "buyer_gstin": buyer_gstin,
        "place_of_supply": buyer_state,
        "seller": order.seller,
        "seller_snapshot": seller,
        "buyer_snapshot": order_data["address"],
        "lines_snapshot": lines_snapshot,
        "subtotal_inr": subtotal,
        "discount_inr": discount,
        "cgst_inr": tax_breakdown.cgst_inr,
        "sgst_inr": tax_breakdown.sgst_inr,
        "igst_inr": tax_breakdown.igst_inr,
        "tax_inr": tax_breakdown.total_tax_inr,
        "shipping_inr": shipping,
        "total_inr": computed_total,
        "total_in_words": words,
    }
    pdf_path = _private_pdf_path(inv_number)
    # Saved first: the PDF shows the date of the record. A failed write undoes both.
    invoice = Invoice.objects.create(**fields, pdf_path=str(pdf_path))
    _write_private_pdf(pdf_path, render_invoice_pdf(invoice, order_number=order.order_number))
    emit(
        EventType.INVOICE_ISSUED,
        invoice,
        {
            "invoice_number": invoice.invoice_number,
            "order_id": invoice.order_id,
            "seller_id": invoice.seller_id,
            "tax_inr": invoice.tax_inr,
            "total_inr": invoice.total_inr,
        },
    )
    from notifications.events import notify_order
    from notifications.models import EmailTemplate

    notify_order(
        EmailTemplate.EVENT_INVOICE_READY,
        order,
        invoice_number=invoice.invoice_number,
    )
    return invoice


def ensure_invoices_for_user(user_id: int) -> None:
    """Issue any missing invoices for a customer's paid orders (e.g. when no worker is running)."""
    from orders.models import Order

    paid_statuses = (
        Order.STATUS_PAID,
        Order.STATUS_PROCESSING,
        Order.STATUS_SHIPPED,
        Order.STATUS_DELIVERED,
    )
    existing_order_ids = Invoice.objects.filter(user_id=user_id).values_list("order_id", flat=True)
    missing_ids = list(
        Order.objects.filter(user_id=user_id, status__in=paid_statuses)
        .exclude(pk__in=existing_order_ids)
        .values_list("pk", flat=True)[:20]
    )
    for oid in missing_ids:
        try:
            issue_invoice_for_order(order_id=oid)
        except Exception:  # noqa: BLE001
            logger.exception("Failed to issue lazy invoice for order %s", oid)


def send_refund_receipt(order: Order, *, amount_inr: Decimal, reference: str) -> bool:
    """Email a receipt for the refund of a cancelled order that never got an invoice (PROD-035).

    A credit note corrects an invoice, so it does not fit here. False when GST is involved: that
    refund needs a GST refund voucher, which finance makes.
    """
    from notifications.events import queue_email

    seller = seller_snapshot(order.seller)
    if seller["gstin"] or order.tax_inr > 0:
        return False
    lines = [
        "This is your receipt for the refund of a cancelled order. No invoice was issued for it.",
        "",
        f"Order: {order.order_number}",
        f"Amount refunded: ₹{amount_inr}",
        f"Date: {timezone.localdate():%d %B %Y}",
        f"Refund reference: {reference}",
        "Reason: order cancelled",
        f"Seller: {_seller_name(seller)}, {_seller_tax_number(seller)}",
    ]
    queue_email(
        recipients=[order.customer_email],
        subject=f"Refund receipt for order {order.order_number}",
        body="\n".join(lines),
    )
    return True


def render_credit_note_pdf(note: CreditNote, *, order_number: str, items: Sequence[str]) -> bytes:
    """The credit note, with the seller and buyer as they are on its invoice."""
    invoice = note.invoice
    seller = invoice.seller_snapshot
    rows = items or [f"Credit for invoice {invoice.invoice_number}"]
    gst = (
        [("Value without GST", _amount(note.amount_inr - note.tax_inr)), *_gst_rows(note)]
        if note.tax_inr > 0
        else []
    )
    return render_document(
        Document(
            title="CREDIT NOTE",
            number=note.credit_note_number,
            facts=[
                ("Date", _date(note.issued_at)),
                ("Original invoice", invoice.invoice_number),
                ("Invoice date", _date(invoice.issued_at)),
                ("Order", order_number),
                ("Financial year", note.financial_year),
            ],
            seller_name=_company_name(seller),
            seller_owner=_seller_owner(seller),
            seller_lines=_seller_lines(seller),
            parties=_parties(invoice),
            columns=[
                Column("No.", 30),
                Column("Returned products" if items else "Description", RIGHT - LEFT - 30),
            ],
            rows=[[str(number), row] for number, row in enumerate(rows, start=1)],
            totals=gst,
            total=("Credited (INR)", _amount(note.amount_inr)),
            notes=[
                ("Amount in words", amount_to_inr_words(note.amount_inr)),
                ("Reason", note.reason),
            ],
            contact=_seller_contact(seller),
            signature=signature_image(invoice.seller.signature_id),  # signed today
            signed_by=_company_name(seller),
        )
    )


@transaction.atomic
def issue_credit_note(
    *,
    invoice_id: int,
    amount_inr: Decimal,
    reason: str,
    items: Sequence[str] = (),
) -> CreditNote:
    """Issue a gap-free credit note linked to an existing invoice.

    ``items`` are the returned products as the document shows them.
    """
    invoice = Invoice.objects.select_related("seller", "order").get(pk=invoice_id)
    if amount_inr <= Decimal("0.00") or amount_inr > invoice.total_inr:
        raise ValidationError("Credit note amount must be between 0 and invoice total.")

    ratio = amount_inr / invoice.total_inr if invoice.total_inr > 0 else Decimal("0")
    cgst = (invoice.cgst_inr * ratio).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sgst = (invoice.sgst_inr * ratio).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    igst = (invoice.igst_inr * ratio).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    tax = cgst + sgst + igst

    fy = get_financial_year()
    cn_number = next_sequential_number(
        doc_type=InvoiceCounter.DOC_CREDIT_NOTE, financial_year=fy, seller=invoice.seller
    )
    pdf_path = _private_pdf_path(cn_number)
    note = CreditNote.objects.create(
        credit_note_number=cn_number,
        financial_year=fy,
        invoice=invoice,
        order_id=invoice.order_id,
        amount_inr=amount_inr,
        cgst_inr=cgst,
        sgst_inr=sgst,
        igst_inr=igst,
        tax_inr=tax,
        reason=reason[:255],
        pdf_path=str(pdf_path),
    )
    _write_private_pdf(
        pdf_path,
        render_credit_note_pdf(note, order_number=invoice.order.order_number, items=items),
    )
    return note


def get_invoice_id_for_order(order_id: int) -> int | None:
    inv = Invoice.objects.filter(order_id=order_id).only("id").first()
    return int(inv.pk) if inv else None


def generate_download_token(invoice_id: int, user_id: int | None) -> str:
    return signing.dumps({"invoice_id": invoice_id, "user_id": user_id}, salt=DOWNLOAD_SALT)


def verify_download_token(token: str) -> dict[str, Any]:
    try:
        return dict(signing.loads(token, salt=DOWNLOAD_SALT, max_age=DOWNLOAD_MAX_AGE_SECONDS))
    except signing.BadSignature as exc:
        raise ValidationError("Invalid or expired download link.") from exc


def get_gst_summary(*, financial_year: str | None = None) -> dict[str, str]:
    inv_qs = Invoice.objects.all()
    cn_qs = CreditNote.objects.all()
    if financial_year:
        inv_qs = inv_qs.filter(financial_year=financial_year)
        cn_qs = cn_qs.filter(financial_year=financial_year)

    inv_total = sum((i.total_inr for i in inv_qs), Decimal("0.00"))
    inv_cgst = sum((i.cgst_inr for i in inv_qs), Decimal("0.00"))
    inv_sgst = sum((i.sgst_inr for i in inv_qs), Decimal("0.00"))
    inv_igst = sum((i.igst_inr for i in inv_qs), Decimal("0.00"))

    cn_total = sum((c.amount_inr for c in cn_qs), Decimal("0.00"))
    cn_cgst = sum((c.cgst_inr for c in cn_qs), Decimal("0.00"))
    cn_sgst = sum((c.sgst_inr for c in cn_qs), Decimal("0.00"))
    cn_igst = sum((c.igst_inr for c in cn_qs), Decimal("0.00"))

    return {
        "financial_year": financial_year or "ALL",
        "net_total_inr": str(inv_total - cn_total),
        "net_cgst_inr": str(inv_cgst - cn_cgst),
        "net_sgst_inr": str(inv_sgst - cn_sgst),
        "net_igst_inr": str(inv_igst - cn_igst),
        "invoice_count": str(inv_qs.count()),
        "credit_note_count": str(cn_qs.count()),
    }


def export_invoice_register_csv() -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        [
            "invoice_number",
            "financial_year",
            "order_id",
            "customer_email",
            "buyer_gstin",
            "place_of_supply",
            "subtotal_inr",
            "cgst_inr",
            "sgst_inr",
            "igst_inr",
            "total_inr",
        ]
    )
    for inv in Invoice.objects.all():
        writer.writerow(
            [
                inv.invoice_number,
                inv.financial_year,
                inv.order_id,
                inv.customer_email,
                inv.buyer_gstin,
                inv.place_of_supply,
                str(inv.subtotal_inr),
                str(inv.cgst_inr),
                str(inv.sgst_inr),
                str(inv.igst_inr),
                str(inv.total_inr),
            ]
        )
    return out.getvalue()


def get_invoices_for_order_ids(order_ids: list[int]) -> list[dict[str, Any]]:
    if not order_ids:
        return []
    return list(
        Invoice.objects.filter(order_id__in=order_ids)
        .order_by("issued_at")
        .values(
            "id",
            "invoice_number",
            "financial_year",
            "order_id",
            "buyer_gstin",
            "subtotal_inr",
            "cgst_inr",
            "sgst_inr",
            "igst_inr",
            "total_inr",
            "issued_at",
        )
    )
