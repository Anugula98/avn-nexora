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


def delivery_by_rate(
    shipping_inr: Decimal, goods: list[tuple[Decimal, Decimal]]
) -> dict[Decimal, Decimal]:
    """The delivery charge by GST rate, to the paisa (PROD-033).

    Delivery is part of the sale, so it has the rate of the goods (CGST Act, sections 8 and
    15(2)(c)). With several rates it is split by value. ``goods``: (value without GST, rate).
    """
    if shipping_inr <= 0 or not goods:
        return {}
    values: dict[Decimal, Decimal] = {}
    for value, rate in goods:
        values[rate] = values.get(rate, Decimal("0.00")) + value
    rates = sorted(values)
    total = sum(values.values(), Decimal("0.00"))
    if total <= 0:  # everything is free: the highest rate is the safe one
        return {rates[-1]: shipping_inr}
    parts = {rate: _round_paisa(shipping_inr * values[rate] / total) for rate in rates}
    biggest = max(rates, key=lambda rate: values[rate])
    parts[biggest] += shipping_inr - sum(parts.values(), Decimal("0.00"))
    return {rate: part for rate, part in parts.items() if part}


def calculate_gst_for_lines(
    *,
    lines: list[TaxLineInput],
    seller_state: str,
    buyer_state: str,
    shipping_inr: Decimal = Decimal("0.00"),
) -> TaxBreakdown:
    """Compute per-line GST split: CGST+SGST for intra-state, IGST for inter-state.

    ``shipping_inr``: the delivery charge without GST, which is taxed like the goods.
    """
    delivery = delivery_by_rate(
        shipping_inr, [(line.line_total_inr - line.discount_inr, line.gst_rate) for line in lines]
    )
    lines = [
        *lines,
        *(TaxLineInput(0, part, Decimal("0.00"), rate) for rate, part in delivery.items()),
    ]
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
