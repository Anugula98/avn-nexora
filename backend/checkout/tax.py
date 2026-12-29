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
    cgst_total = Decimal("0.00")
    sgst_total = Decimal("0.00")
    igst_total = Decimal("0.00")
    from tax.services import calculate_gst_breakdown, resolve_jurisdiction

    jurisdictions = (resolve_jurisdiction(seller_state), resolve_jurisdiction(buyer_state))
    for line in lines:
        res = calculate_gst_breakdown(
            amount_inr=line.line_total_inr,
            gst_rate=line.gst_rate,
            price_includes_tax=False,
            seller_state=seller_state,
            buyer_state=buyer_state,
            discount_inr=line.discount_inr,
            jurisdictions=jurisdictions,
        )
        cgst_total += Decimal(res["cgst_inr"])
        sgst_total += Decimal(res["sgst_inr"]) + Decimal(res["utgst_inr"])
        igst_total += Decimal(res["igst_inr"])

    total_tax = cgst_total + sgst_total + igst_total
    return TaxBreakdown(
        cgst_inr=cgst_total,
        sgst_inr=sgst_total,
        igst_inr=igst_total,
        total_tax_inr=total_tax,
    )
