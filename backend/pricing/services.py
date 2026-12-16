from __future__ import annotations

from dataclasses import asdict
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Max

from audit.services import record_audit_event
from checkout.sellers import charges_gst
from pricing.calculator import (
    PricingInputs,
    QuantityBreakRule,
    calculate_print_price,
    estimate_rough_weight_and_time,
)
from pricing.models import FinishRate, MaterialRate, PricingConfigVersion, QuantityBreak
from printing.services import get_configuration_pricing_context


class PricingConfigNotFoundError(ValueError):
    """Raised when no active or requested PricingConfigVersion exists."""


class PricingRateNotFoundError(ValueError):
    """Raised when a material rate is missing for the pricing version."""


def get_pricing_version(version_number: int | None = None) -> PricingConfigVersion:
    qs = PricingConfigVersion.objects.prefetch_related(
        "material_rates",
        "finish_rates",
        "quantity_breaks",
    )
    if version_number is not None:
        obj = qs.filter(version=version_number).first()
        if obj is None:
            raise PricingConfigNotFoundError(f"Pricing version {version_number} not found.")
        return obj

    obj = qs.filter(is_active=True).order_by("-version").first()
    if obj is None:
        raise PricingConfigNotFoundError("No active pricing configuration version exists.")
    return obj


@transaction.atomic
def create_new_pricing_version(
    *,
    actor: Any,
    data: dict[str, Any],
) -> PricingConfigVersion:
    """Create a new immutable PricingConfigVersion and mark prior versions inactive."""
    max_ver = PricingConfigVersion.objects.aggregate(m=Max("version")).get("m") or 0
    next_version = int(max_ver) + 1

    PricingConfigVersion.objects.filter(is_active=True).update(is_active=False)

    version_obj = PricingConfigVersion.objects.create(
        version=next_version,
        is_active=True,
        notes=str(data.get("notes", "")),
        machine_rate_per_hour_inr=data["machine_rate_per_hour_inr"],
        electricity_rate_per_hour_inr=data.get("electricity_rate_per_hour_inr", Decimal("0.00")),
        depreciation_rate_per_hour_inr=data.get("depreciation_rate_per_hour_inr", Decimal("0.00")),
        labour_per_unit_inr=data.get("labour_per_unit_inr", Decimal("0.00")),
        packaging_per_unit_inr=data.get("packaging_per_unit_inr", Decimal("0.00")),
        wastage_percent=data.get("wastage_percent", Decimal("10.00")),
        markup_percent=data.get("markup_percent", Decimal("30.00")),
        minimum_charge_inr=data.get("minimum_charge_inr", Decimal("100.00")),
        gst_rate_percent=data.get("gst_rate_percent", Decimal("18.00")),
        default_throughput_cm3_per_hour=data.get(
            "default_throughput_cm3_per_hour",
            Decimal("12.00"),
        ),
        infill_shell_factor=data.get("infill_shell_factor", Decimal("0.2500")),
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
    )

    for mat in data.get("material_rates", []):
        MaterialRate.objects.create(pricing_version=version_obj, **mat)

    for fin in data.get("finish_rates", []):
        FinishRate.objects.create(pricing_version=version_obj, **fin)

    for qb in data.get("quantity_breaks", []):
        QuantityBreak.objects.create(pricing_version=version_obj, **qb)

    record_audit_event(
        action="create",
        model_name="pricing.PricingConfigVersion",
        object_id=str(version_obj.pk),
        actor=actor,
        new_values={"version": version_obj.version},
    )
    return version_obj


def estimate_price(
    *,
    volume_cm3: Decimal,
    material_code: str,
    infill_percent: int,
    quantity: int,
    finish_name: str = "",
    shipping_inr: Decimal = Decimal("0.00"),
    version_number: int | None = None,
) -> dict[str, Any]:
    """Estimate rough weight/time and itemized price under a versioned PricingConfigVersion."""
    pv = get_pricing_version(version_number=version_number)
    mat_rate = next(
        (m for m in pv.material_rates.all() if m.material_code == material_code),
        None,
    )
    if mat_rate is None:
        raise PricingRateNotFoundError(
            f"No material rate configured for '{material_code}' in pricing v{pv.version}."
        )

    finish_rate_val = Decimal("0.00")
    if finish_name:
        fin_rate = next(
            (f for f in pv.finish_rates.all() if f.finish_name == finish_name),
            None,
        )
        if fin_rate is not None:
            finish_rate_val = fin_rate.rate_per_unit_inr

    throughput = mat_rate.throughput_cm3_per_hour or pv.default_throughput_cm3_per_hour
    rough = estimate_rough_weight_and_time(
        volume_cm3=volume_cm3,
        density_g_per_cm3=mat_rate.density_g_per_cm3,
        infill_percent=infill_percent,
        infill_shell_factor=pv.infill_shell_factor,
        throughput_cm3_per_hour=throughput,
    )

    breaks = tuple(
        QuantityBreakRule(min_quantity=qb.min_quantity, discount_percent=qb.discount_percent)
        for qb in pv.quantity_breaks.all()
    )

    breakdown = calculate_print_price(
        PricingInputs(
            grams=rough.estimated_grams,
            hours=rough.estimated_hours,
            quantity=quantity,
            rate_per_gram_inr=mat_rate.rate_per_gram_inr,
            wastage_percent=pv.wastage_percent,
            machine_rate_per_hour_inr=pv.machine_rate_per_hour_inr,
            electricity_rate_per_hour_inr=pv.electricity_rate_per_hour_inr,
            depreciation_rate_per_hour_inr=pv.depreciation_rate_per_hour_inr,
            finishing_per_unit_inr=finish_rate_val,
            labour_per_unit_inr=pv.labour_per_unit_inr,
            packaging_per_unit_inr=pv.packaging_per_unit_inr,
            markup_percent=pv.markup_percent,
            minimum_charge_inr=pv.minimum_charge_inr,
            gst_rate_percent=pv.gst_rate_percent if charges_gst() else Decimal("0.00"),
            shipping_inr=shipping_inr,
            quantity_breaks=breaks,
        )
    )

    return {
        "pricing_version": pv.version,
        "estimate": {
            "estimated_grams": str(rough.estimated_grams),
            "estimated_hours": str(rough.estimated_hours),
            "is_rough_estimate": rough.is_rough_estimate,
            "estimate_label": rough.estimate_label,
            "inputs_used": rough.inputs_used,
        },
        "breakdown": {
            k: str(v) if isinstance(v, Decimal) else v for k, v in asdict(breakdown).items()
        },
    }


def estimate_for_configuration(
    *,
    configuration_id: str,
    user: Any = None,
    session_key: str = "",
    shipping_inr: Decimal = Decimal("0.00"),
    version_number: int | None = None,
) -> dict[str, Any]:
    """Compute a rough price estimate for a saved ModelConfiguration."""
    ctx = get_configuration_pricing_context(
        configuration_id=configuration_id,
        user=user,
        session_key=session_key,
    )
    result = estimate_price(
        volume_cm3=ctx["volume_cm3"],
        material_code=ctx["material_code"],
        infill_percent=ctx["infill_percent"],
        quantity=ctx["quantity"],
        finish_name=ctx["finish_name"],
        shipping_inr=shipping_inr,
        version_number=version_number,
    )
    result["configuration_id"] = ctx["configuration_id"]
    return result


def get_actual_cost_rates(material_code: str) -> dict[str, Decimal]:
    """Return active rate_per_gram, machine_rate_per_hour, and labour_per_unit."""
    try:
        pv = get_pricing_version()
    except PricingConfigNotFoundError:
        return {
            "rate_per_gram_inr": Decimal("0.00"),
            "machine_rate_per_hour_inr": Decimal("0.00"),
            "labour_per_unit_inr": Decimal("0.00"),
        }
    mat = next((m for m in pv.material_rates.all() if m.material_code == material_code), None)
    return {
        "rate_per_gram_inr": mat.rate_per_gram_inr if mat else Decimal("0.00"),
        "machine_rate_per_hour_inr": (
            pv.machine_rate_per_hour_inr
            + pv.electricity_rate_per_hour_inr
            + pv.depreciation_rate_per_hour_inr
        ),
        "labour_per_unit_inr": pv.labour_per_unit_inr,
    }
