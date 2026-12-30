"""The accounting files: one function and one documented column list per CSV.

Columns are described in docs/ACCOUNTING_EXPORT.md (a test compares the two).
"""

from __future__ import annotations

import csv
import io
import zipfile
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.db.models.functions import Coalesce
from django.utils import timezone

from accounting.models import AccountingExport
from invoices.models import CreditNote, Invoice
from invoices.services import place_of_supply, taxed_delivery
from payments.models import Payment, ReconciliationMismatch, Refund

INDIA = ZoneInfo("Asia/Kolkata")
PAISA = Decimal("0.01")
ZERO = Decimal("0.00")
REVIEW_NOTE = (
    "These formats have not been reviewed by an accountant. Have them checked before using them "
    "for GST returns or any other filing."
)
GST_PARTS = ("taxable_inr", "cgst_inr", "sgst_inr", "igst_inr")

#: File -> columns. Names ending in "_inr" are money and are added up in the TOTAL row.
COLUMNS: dict[str, dict[str, str]] = {
    "sales_register": {
        "invoice_number": "Invoice number",
        "invoice_date": "Date of issue",
        "financial_year": "Financial year of the number series",
        "order_number": "Order",
        "buyer_name": "Recipient on the invoice",
        "buyer_gstin": "Empty for unregistered buyers",
        "place_of_supply": "State code and name",
        "subtotal_inr": "Goods before discount, without GST",
        "discount_inr": "Discount",
        "taxable_inr": "Subtotal less discount",
        "cgst_inr": "CGST",
        "sgst_inr": "SGST or UTGST",
        "igst_inr": "IGST",
        "tax_inr": "CGST + SGST + IGST, also on shipping",
        "shipping_inr": "Shipping charged, without GST",
        "total_inr": "Invoice total",
    },
    "gst_summary": {
        "document_type": "invoice or credit_note (credit notes are negative)",
        "place_of_supply": "State code and name",
        "gst_rate": "GST percent, delivery included; 'shipping' or 'rounding': no rate",
        "taxable_inr": "Value without GST",
        "cgst_inr": "CGST",
        "sgst_inr": "SGST or UTGST",
        "igst_inr": "IGST",
        "total_inr": "Value and GST together",
    },
    "payments": {
        "payment_date": "Date the money was captured",
        "order_number": "Order",
        "provider": "Payment gateway",
        "provider_payment_id": "Payment id at the gateway",
        "status": "Payment status now",
        "amount_inr": "Amount captured, before any refund",
    },
    "refunds": {
        "refund_date": "Date the refund was made",
        "order_number": "Order",
        "provider": "Payment gateway",
        "provider_payment_id": "Payment that was refunded",
        "provider_refund_id": "Refund id at the gateway",
        "status": "pending, processed or failed",
        "requested_amount": "Amount asked for (not added up)",
        "refunded_inr": "The same amount, or 0 if the refund failed",
        "reason": "Reason",
    },
    "credit_notes": {
        "credit_note_number": "Credit note number",
        "credit_note_date": "Date of issue",
        "financial_year": "Financial year of the number series",
        "invoice_number": "Invoice it corrects",
        "invoice_date": "Date of that invoice",
        "order_number": "Order",
        "buyer_gstin": "Empty for unregistered buyers",
        "place_of_supply": "State code and name",
        "value_inr": "Credit without GST",
        "cgst_inr": "CGST reversed",
        "sgst_inr": "SGST or UTGST reversed",
        "igst_inr": "IGST reversed",
        "tax_inr": "CGST + SGST + IGST",
        "total_inr": "Credit note total",
        "reason": "Reason",
    },
    "shipping_charges": {
        "invoice_number": "Invoice number",
        "invoice_date": "Date of issue",
        "order_number": "Order",
        "place_of_supply": "State code and name",
        "shipping_inr": "Shipping charged to the customer (not what the courier charges you)",
    },
    "gateway_reconciliation": {
        "order_number": "Order with a payment, refund, invoice or credit note in the range",
        "captured_inr": "Payments captured in the range",
        "refunded_inr": "Refunds in the range, except failed ones",
        "net_received_inr": "Captured less refunded",
        "invoiced_inr": "Invoices issued in the range",
        "credited_inr": "Credit notes issued in the range",
        "net_invoiced_inr": "Invoiced less credited",
        "difference_inr": "Net received less net invoiced; explain every value that is not 0",
        "open_gateway_issues": "Unresolved differences: gateway status, our amount, gateway amount",
    },
}


class TotalsMismatchError(Exception):
    """The files disagree with each other, so they must not be handed out."""


@dataclass
class Records:
    invoices: list[Invoice]
    credit_notes: list[CreditNote]
    payments: list[Payment]
    refunds: list[Refund]
    issues: list[ReconciliationMismatch] = field(default_factory=list)


def load(export: AccountingExport) -> Records:
    """Everything that happened in the range, by Indian date."""
    start = datetime.combine(export.date_from, time.min, tzinfo=INDIA)
    end = datetime.combine(export.date_to + timedelta(days=1), time.min, tzinfo=INDIA)
    invoices = Invoice.objects.filter(
        seller=export.seller, issued_at__gte=start, issued_at__lt=end
    ).select_related("order")
    notes = CreditNote.objects.filter(
        invoice__seller=export.seller, issued_at__gte=start, issued_at__lt=end
    ).select_related("order", "invoice")
    payments = (
        Payment.objects.filter(
            order__seller=export.seller,
            status__in=(
                Payment.STATUS_CAPTURED,
                Payment.STATUS_PARTIALLY_REFUNDED,
                Payment.STATUS_REFUNDED,
            ),
        )
        .annotate(paid_at=Coalesce("captured_at", "created_at"))
        .filter(paid_at__gte=start, paid_at__lt=end)
        .select_related("order")
    )
    refunds = Refund.objects.filter(
        payment__order__seller=export.seller, created_at__gte=start, created_at__lt=end
    ).select_related("payment__order")
    return Records(
        invoices=list(invoices.order_by("issued_at", "id")),
        credit_notes=list(notes.order_by("issued_at", "id")),
        payments=list(payments.order_by("paid_at", "id")),
        refunds=list(refunds.order_by("created_at", "id")),
        # Whenever it was found: the daily check may notice a problem after the range has ended.
        issues=list(
            ReconciliationMismatch.objects.filter(
                payment__order__seller=export.seller, resolved=False
            )
            .select_related("payment")
            .order_by("created_at", "id")
        ),
    )


def _day(moment: datetime) -> str:
    return moment.astimezone(INDIA).date().isoformat()


def _share(amount: Decimal, weights: list[Decimal]) -> list[Decimal]:
    """Split an amount in proportion, so that the parts add up to it exactly."""
    total = sum(weights, ZERO)
    if not total:
        return [amount, *[ZERO] * (len(weights) - 1)]
    parts = [(amount * w / total).quantize(PAISA, rounding=ROUND_HALF_UP) for w in weights]
    parts[weights.index(max(weights))] += amount - sum(parts, ZERO)
    return parts


def _by_rate(invoice: Invoice) -> dict[str, list[Decimal]]:
    """rate -> [taxable, cgst, sgst, igst]. Adds up to the invoice total exactly."""
    result: dict[str, list[Decimal]] = defaultdict(lambda: [ZERO] * 4)

    def add(rate: str, *parts: Decimal) -> None:
        result[rate] = [a + b for a, b in zip(result[rate], parts, strict=True)]

    def add_taxed(taxable: Decimal, rate: Decimal) -> None:
        tax = (taxable * rate / 100).quantize(PAISA, rounding=ROUND_HALF_UP)
        if invoice.igst_inr:
            add(f"{rate:.2f}", taxable, ZERO, ZERO, tax)
        else:
            cgst = (tax / 2).quantize(PAISA, rounding=ROUND_HALF_UP)
            add(f"{rate:.2f}", taxable, cgst, tax - cgst, ZERO)

    for line in invoice.lines_snapshot:
        # As tax.services.calculate_gst_breakdown does it for each line.
        add_taxed(Decimal(line["taxable_value_inr"]), Decimal(line["gst_rate"]))
    delivery = taxed_delivery(invoice)
    for rate, part in delivery.items():
        add_taxed(part, rate)
    # The invoice decides. A discount split over lines can be a paisa off; show it, don't hide it.
    actual = (
        invoice.subtotal_inr - invoice.discount_inr + sum(delivery.values(), ZERO),
        invoice.cgst_inr,
        invoice.sgst_inr,
        invoice.igst_inr,
    )
    found = [sum(column, ZERO) for column in zip(*result.values(), strict=True)] or [ZERO] * 4
    rounding = [a - f for a, f in zip(actual, found, strict=True)]
    if any(rounding):
        add("rounding", *rounding)
    if invoice.shipping_inr and not delivery:
        add("shipping", invoice.shipping_inr, ZERO, ZERO, ZERO)
    return result


def _gst_summary(records: Records) -> Iterable[dict[str, Any]]:
    groups: dict[tuple[str, str, str], list[Decimal]] = defaultdict(lambda: [ZERO] * 4)

    def add(document: str, invoice: Invoice, rates: dict[str, list[Decimal]]) -> None:
        for rate, parts in rates.items():
            key = (document, place_of_supply(invoice.place_of_supply), rate)
            groups[key] = [a + b for a, b in zip(groups[key], parts, strict=True)]

    for invoice in records.invoices:
        add("invoice", invoice, _by_rate(invoice))
    for note in records.credit_notes:
        # A credit note has no lines: its GST was worked out as a share of the whole invoice.
        rates = _by_rate(note.invoice)
        amounts = (note.amount_inr - note.tax_inr, note.cgst_inr, note.sgst_inr, note.igst_inr)
        shares = [
            _share(-amount, [max(parts[i], ZERO) for parts in rates.values()])
            for i, amount in enumerate(amounts)
        ]
        per_rate = [list(parts) for parts in zip(*shares, strict=True)]
        add("credit_note", note.invoice, dict(zip(rates, per_rate, strict=True)))
    order = {"invoice": 0, "credit_note": 1}
    for (document, place, rate), parts in sorted(
        groups.items(), key=lambda g: (order[g[0][0]], g[0][1:])
    ):
        yield {
            "document_type": document,
            "place_of_supply": place,
            "gst_rate": rate,
            **dict(zip(GST_PARTS, parts, strict=True)),
            "total_inr": sum(parts, ZERO),
        }


def _reconciliation(records: Records) -> Iterable[dict[str, Any]]:
    orders: dict[int, dict[str, Any]] = {}

    def row(order: Any) -> dict[str, Any]:
        return orders.setdefault(
            order.pk,
            {
                "order_number": order.order_number,
                "captured_inr": ZERO,
                "refunded_inr": ZERO,
                "invoiced_inr": ZERO,
                "credited_inr": ZERO,
            },
        )

    for payment in records.payments:
        row(payment.order)["captured_inr"] += payment.amount_inr
    for refund in records.refunds:
        if refund.status != Refund.STATUS_FAILED:
            row(refund.payment.order)["refunded_inr"] += refund.amount_inr
        else:
            row(refund.payment.order)
    for invoice in records.invoices:
        row(invoice.order)["invoiced_inr"] += invoice.total_inr
    for note in records.credit_notes:
        row(note.order)["credited_inr"] += note.amount_inr
    issues: dict[int, list[str]] = defaultdict(list)
    for issue in records.issues:
        ours = Decimal(issue.local_amount_paise) / 100
        theirs = Decimal(issue.provider_amount_paise) / 100
        issues[issue.payment.order_id].append(
            f"{issue.provider_status} (ours {ours:.2f}, gateway {theirs:.2f})"
        )
    for order_id, data in sorted(orders.items()):
        received = data["captured_inr"] - data["refunded_inr"]
        invoiced = data["invoiced_inr"] - data["credited_inr"]
        yield {
            **data,
            "net_received_inr": received,
            "net_invoiced_inr": invoiced,
            "difference_inr": received - invoiced,
            "open_gateway_issues": "; ".join(issues[order_id]),
        }


def build_rows(records: Records) -> dict[str, list[dict[str, Any]]]:
    return {
        "sales_register": [
            {
                "invoice_number": i.invoice_number,
                "invoice_date": _day(i.issued_at),
                "financial_year": i.financial_year,
                "order_number": i.order.order_number,
                "buyer_name": i.buyer_snapshot.get("recipient_name", ""),
                "buyer_gstin": i.buyer_gstin,
                "place_of_supply": place_of_supply(i.place_of_supply),
                "subtotal_inr": i.subtotal_inr,
                "discount_inr": i.discount_inr,
                "taxable_inr": i.subtotal_inr - i.discount_inr,
                "cgst_inr": i.cgst_inr,
                "sgst_inr": i.sgst_inr,
                "igst_inr": i.igst_inr,
                "tax_inr": i.tax_inr,
                "shipping_inr": i.shipping_inr,
                "total_inr": i.total_inr,
            }
            for i in records.invoices
        ],
        "gst_summary": list(_gst_summary(records)),
        "payments": [
            {
                "payment_date": _day(p.captured_at or p.created_at),
                "order_number": p.order.order_number,
                "provider": p.provider,
                "provider_payment_id": p.provider_payment_id,
                "status": p.status,
                "amount_inr": p.amount_inr,
            }
            for p in records.payments
        ],
        "refunds": [
            {
                "refund_date": _day(r.created_at),
                "order_number": r.payment.order.order_number,
                "provider": r.payment.provider,
                "provider_payment_id": r.payment.provider_payment_id,
                "provider_refund_id": r.provider_refund_id,
                "status": r.status,
                "requested_amount": r.amount_inr,
                "refunded_inr": ZERO if r.status == Refund.STATUS_FAILED else r.amount_inr,
                "reason": r.reason,
            }
            for r in records.refunds
        ],
        "credit_notes": [
            {
                "credit_note_number": c.credit_note_number,
                "credit_note_date": _day(c.issued_at),
                "financial_year": c.financial_year,
                "invoice_number": c.invoice.invoice_number,
                "invoice_date": _day(c.invoice.issued_at),
                "order_number": c.order.order_number,
                "buyer_gstin": c.invoice.buyer_gstin,
                "place_of_supply": place_of_supply(c.invoice.place_of_supply),
                "value_inr": c.amount_inr - c.tax_inr,
                "cgst_inr": c.cgst_inr,
                "sgst_inr": c.sgst_inr,
                "igst_inr": c.igst_inr,
                "tax_inr": c.tax_inr,
                "total_inr": c.amount_inr,
                "reason": c.reason,
            }
            for c in records.credit_notes
        ],
        "shipping_charges": [
            {
                "invoice_number": i.invoice_number,
                "invoice_date": _day(i.issued_at),
                "order_number": i.order.order_number,
                "place_of_supply": place_of_supply(i.place_of_supply),
                "shipping_inr": i.shipping_inr,
            }
            for i in records.invoices
            if i.shipping_inr
        ],
        "gateway_reconciliation": list(_reconciliation(records)),
    }


def totals(name: str, rows: list[dict[str, Any]]) -> dict[str, Decimal]:
    return {c: sum((r[c] for r in rows), ZERO) for c in COLUMNS[name] if c.endswith("_inr")}


def _check(total: dict[str, dict[str, Decimal]]) -> None:
    sales, notes = total["sales_register"], total["credit_notes"]
    gst, gateway = total["gst_summary"], total["gateway_reconciliation"]
    pairs = {
        "GST summary total": (gst["total_inr"], sales["total_inr"] - notes["total_inr"]),
        **{
            f"GST summary {c}": (gst[c], sales[c] - notes[c])
            for c in ("cgst_inr", "sgst_inr", "igst_inr")
        },
        "shipping": (total["shipping_charges"]["shipping_inr"], sales["shipping_inr"]),
        "gateway captured": (gateway["captured_inr"], total["payments"]["amount_inr"]),
        "gateway refunded": (gateway["refunded_inr"], total["refunds"]["refunded_inr"]),
        "gateway net invoiced": (
            gateway["net_invoiced_inr"],
            sales["total_inr"] - notes["total_inr"],
        ),
    }
    if wrong := [f"{name}: {a} is not {b}" for name, (a, b) in pairs.items() if a != b]:
        raise TotalsMismatchError("; ".join(wrong))


def _cell(value: Any) -> str:
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    text = str(value)
    # Customers choose some of this text: stop a spreadsheet from running it as a formula.
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def _csv(name: str, rows: list[dict[str, Any]], total: dict[str, Decimal]) -> bytes:
    columns = list(COLUMNS[name])
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)
    for row in rows:
        writer.writerow([_cell(row[c]) for c in columns])
    writer.writerow(
        ["TOTAL", *[_cell(total[c]) if c in total else "" for c in columns[1:]]]
    )
    return out.getvalue().encode("utf-8-sig")  # with a BOM, or Excel misreads names


def _readme(export: AccountingExport) -> bytes:
    lines = [
        "ACCOUNTING EXPORT - NEEDS ACCOUNTANT REVIEW",
        REVIEW_NOTE,
        "",
        f"Seller: {export.seller.legal_name} (GSTIN {export.seller.gstin or 'none'})",
        f"From {export.date_from} to {export.date_to}, both included, Indian time",
        f"Made: {timezone.now().astimezone(INDIA):%Y-%m-%d %H:%M} Indian time",
        "",
        "Amounts are in rupees. The last row of each file, TOTAL, adds up the _inr columns.",
    ]
    for name, columns in COLUMNS.items():
        lines += ["", f"{name}.csv", *[f"  {c}: {text}" for c, text in columns.items()]]
    return "\r\n".join(lines).encode("utf-8")


def build_zip(export: AccountingExport) -> bytes:
    rows = build_rows(load(export))
    total = {name: totals(name, rows[name]) for name in COLUMNS}
    _check(total)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("README.txt", _readme(export))
        for name in COLUMNS:
            archive.writestr(f"{name}.csv", _csv(name, rows[name], total[name]))
    return out.getvalue()
