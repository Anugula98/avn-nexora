from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

PAISA = Decimal("0.01")


def _round_paisa(amount: Decimal) -> Decimal:
    return amount.quantize(PAISA, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class TaxLineInput:
    variant_id: int
    line_total_inr: Decimal
    discount_inr: Decimal
    gst_rate: Decimal


@dataclass(frozen=True)
class TaxBreakdown:
    cgst_inr: Decimal
    sgst_inr: Decimal
    igst_inr: Decimal
    total_tax_inr: Decimal


def calculate_gst_for_lines(
    *,
    lines: list[TaxLineInput],
    seller_state: str,
    buyer_state: str,
) -> TaxBreakdown:
    """Compute per-line GST split: CGST+SGST for intra-state, IGST for inter-state."""
    same_state = seller_state.strip().lower() == buyer_state.strip().lower()
    cgst_total = Decimal("0.00")
    sgst_total = Decimal("0.00")
    igst_total = Decimal("0.00")

    for line in lines:
        taxable = max(Decimal("0.00"), line.line_total_inr - line.discount_inr)
        line_tax = _round_paisa(taxable * line.gst_rate / Decimal("100"))
        if same_state:
            half = _round_paisa(line_tax / Decimal("2"))
            cgst_total += half
            sgst_total += line_tax - half
        else:
            igst_total += line_tax

    total_tax = cgst_total + sgst_total + igst_total
    return TaxBreakdown(
        cgst_inr=cgst_total,
        sgst_inr=sgst_total,
        igst_inr=igst_total,
        total_tax_inr=total_tax,
    )
