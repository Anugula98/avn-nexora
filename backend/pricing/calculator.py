from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

PAISA = Decimal("0.01")
METRIC_PRECISION = Decimal("0.0001")
HUNDRED = Decimal("100")


def round_inr(value: Decimal) -> Decimal:
    """Round an INR Decimal value to 2 decimal places using ROUND_HALF_UP (paisa)."""
    return value.quantize(PAISA, rounding=ROUND_HALF_UP)


def round_metric(value: Decimal) -> Decimal:
    """Round an intermediate weight/time Decimal value to 4 decimal places."""
    return value.quantize(METRIC_PRECISION, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class QuantityBreakRule:
    min_quantity: int
    discount_percent: Decimal


@dataclass(frozen=True)
class RoughEstimate:
    estimated_grams: Decimal
    estimated_hours: Decimal
    is_rough_estimate: bool
    estimate_label: str
    inputs_used: dict[str, str]


@dataclass(frozen=True)
class PricingInputs:
    grams: Decimal
    hours: Decimal
    quantity: int
    rate_per_gram_inr: Decimal
    wastage_percent: Decimal
    machine_rate_per_hour_inr: Decimal
    electricity_rate_per_hour_inr: Decimal
    depreciation_rate_per_hour_inr: Decimal
    finishing_per_unit_inr: Decimal
    labour_per_unit_inr: Decimal
    packaging_per_unit_inr: Decimal
    markup_percent: Decimal
    minimum_charge_inr: Decimal
    gst_rate_percent: Decimal
    shipping_inr: Decimal = Decimal("0.00")
    quantity_breaks: tuple[QuantityBreakRule, ...] = ()


@dataclass(frozen=True)
class PriceBreakdown:
    material_cost_inr: Decimal
    machine_cost_inr: Decimal
    electricity_cost_inr: Decimal
    depreciation_cost_inr: Decimal
    finishing_cost_inr: Decimal
    labour_cost_inr: Decimal
    packaging_cost_inr: Decimal
    unit_cost_inr: Decimal
    unit_price_before_discount_inr: Decimal
    quantity_discount_percent: Decimal
    unit_price_inr: Decimal
    line_total_inr: Decimal
    minimum_charge_applied: bool
    subtotal_inr: Decimal
    gst_amount_inr: Decimal
    shipping_inr: Decimal
    total_inr: Decimal


def estimate_rough_weight_and_time(
    *,
    volume_cm3: Decimal,
    density_g_per_cm3: Decimal,
    infill_percent: int,
    infill_shell_factor: Decimal,
    throughput_cm3_per_hour: Decimal,
) -> RoughEstimate:
    """Estimate rough filament grams and print hours from volume, density, and infill."""
    if volume_cm3 < 0:
        raise ValueError("volume_cm3 cannot be negative.")
    if density_g_per_cm3 <= 0:
        raise ValueError("density_g_per_cm3 must be positive.")
    if throughput_cm3_per_hour <= 0:
        raise ValueError("throughput_cm3_per_hour must be positive.")
    if not (0 <= infill_percent <= 100):
        raise ValueError("infill_percent must be between 0 and 100.")
    if not (Decimal("0") <= infill_shell_factor <= Decimal("1")):
        raise ValueError("infill_shell_factor must be between 0 and 1.")

    infill_ratio = Decimal(infill_percent) / HUNDRED
    effective_fill = infill_shell_factor + (Decimal("1") - infill_shell_factor) * infill_ratio
    effective_volume_cm3 = volume_cm3 * effective_fill
    estimated_grams = round_metric(effective_volume_cm3 * density_g_per_cm3)
    estimated_hours = round_metric(effective_volume_cm3 / throughput_cm3_per_hour)

    return RoughEstimate(
        estimated_grams=estimated_grams,
        estimated_hours=estimated_hours,
        is_rough_estimate=True,
        estimate_label="Rough estimate (volume x density x infill formula; not slicer output)",
        inputs_used={
            "volume_cm3": str(volume_cm3),
            "density_g_per_cm3": str(density_g_per_cm3),
            "infill_percent": str(infill_percent),
            "infill_shell_factor": str(infill_shell_factor),
            "effective_fill_factor": str(round_metric(effective_fill)),
            "throughput_cm3_per_hour": str(throughput_cm3_per_hour),
        },
    )


def _select_discount_and_floor(
    *,
    quantity: int,
    unit_price_before_discount: Decimal,
    quantity_breaks: tuple[QuantityBreakRule, ...],
) -> tuple[Decimal, Decimal]:
    """Return (applied_discount_percent, monotonic_floor_total) for the given quantity."""
    sorted_breaks = sorted(quantity_breaks, key=lambda b: b.min_quantity)
    applied_discount = Decimal("0.00")
    floor_total = Decimal("0.00")
    prev_discount = Decimal("0.00")

    for rule in sorted_breaks:
        if quantity >= rule.min_quantity:
            if rule.min_quantity > 1:
                prev_unit = round_inr(
                    unit_price_before_discount * (Decimal("1") - prev_discount / HUNDRED)
                )
                tier_floor = round_inr(prev_unit * Decimal(rule.min_quantity - 1))
                floor_total = max(floor_total, tier_floor)
            applied_discount = rule.discount_percent
            prev_discount = rule.discount_percent

    return applied_discount, floor_total


def calculate_print_price(inputs: PricingInputs) -> PriceBreakdown:
    """Compute itemized custom-print pricing using Decimal and ROUND_HALF_UP paisa rounding."""
    if inputs.grams < 0 or inputs.hours < 0:
        raise ValueError("grams and hours must be non-negative.")
    if inputs.quantity < 1:
        raise ValueError("quantity must be at least 1.")

    material_cost = round_inr(
        inputs.grams * inputs.rate_per_gram_inr * (Decimal("1") + inputs.wastage_percent / HUNDRED)
    )
    machine_cost = round_inr(inputs.hours * inputs.machine_rate_per_hour_inr)
    electricity_cost = round_inr(inputs.hours * inputs.electricity_rate_per_hour_inr)
    depreciation_cost = round_inr(inputs.hours * inputs.depreciation_rate_per_hour_inr)
    finishing_cost = round_inr(inputs.finishing_per_unit_inr)
    labour_cost = round_inr(inputs.labour_per_unit_inr)
    packaging_cost = round_inr(inputs.packaging_per_unit_inr)

    unit_cost = round_inr(
        material_cost
        + machine_cost
        + electricity_cost
        + depreciation_cost
        + finishing_cost
        + labour_cost
        + packaging_cost
    )
    unit_price_before_discount = round_inr(
        unit_cost * (Decimal("1") + inputs.markup_percent / HUNDRED)
    )

    discount_pct, monotonic_floor = _select_discount_and_floor(
        quantity=inputs.quantity,
        unit_price_before_discount=unit_price_before_discount,
        quantity_breaks=inputs.quantity_breaks,
    )
    unit_price = round_inr(unit_price_before_discount * (Decimal("1") - discount_pct / HUNDRED))
    raw_line_total = round_inr(unit_price * Decimal(inputs.quantity))
    line_total = max(raw_line_total, monotonic_floor)

    min_charge = round_inr(inputs.minimum_charge_inr)
    minimum_charge_applied = line_total < min_charge
    subtotal = max(line_total, min_charge)

    gst_amount = round_inr(subtotal * (inputs.gst_rate_percent / HUNDRED))
    shipping = round_inr(inputs.shipping_inr)
    total = round_inr(subtotal + gst_amount + shipping)

    return PriceBreakdown(
        material_cost_inr=material_cost,
        machine_cost_inr=machine_cost,
        electricity_cost_inr=electricity_cost,
        depreciation_cost_inr=depreciation_cost,
        finishing_cost_inr=finishing_cost,
        labour_cost_inr=labour_cost,
        packaging_cost_inr=packaging_cost,
        unit_cost_inr=unit_cost,
        unit_price_before_discount_inr=unit_price_before_discount,
        quantity_discount_percent=discount_pct,
        unit_price_inr=unit_price,
        line_total_inr=line_total,
        minimum_charge_applied=minimum_charge_applied,
        subtotal_inr=subtotal,
        gst_amount_inr=gst_amount,
        shipping_inr=shipping,
        total_inr=total,
    )
