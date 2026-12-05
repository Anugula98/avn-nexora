from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CUSTOMER, ROLE_QUOTATION_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from pricing.calculator import (
    PricingInputs,
    QuantityBreakRule,
    calculate_print_price,
    estimate_rough_weight_and_time,
    round_inr,
)
from pricing.services import create_new_pricing_version, estimate_price

User = get_user_model()


def test_every_formula_term_and_rounding():
    # Exact hand calculation:
    # grams = 50.0000, rate = 2.0000, wastage = 10% -> material = 50 * 2 * 1.10 = 110.00
    # hours = 2.0000, machine = 100.00, electricity = 15.00, depreciation = 25.00
    #   -> machine = 200.00, electricity = 30.00, depreciation = 50.00
    # finishing = 20.00, labour = 30.00, packaging = 10.00
    # unit_cost = 110 + 200 + 30 + 50 + 20 + 30 + 10 = 450.00
    # markup = 20% -> unit_price_before_discount = 450 * 1.20 = 540.00
    # quantity = 2, no break -> line_total = 1080.00 >= min_charge (150.00)
    # gst = 18% -> gst_amount = 1080 * 0.18 = 194.40
    # shipping = 60.00 -> total = 1080 + 194.40 + 60.00 = 1334.40
    res = calculate_print_price(
        PricingInputs(
            grams=Decimal("50"),
            hours=Decimal("2"),
            quantity=2,
            rate_per_gram_inr=Decimal("2.00"),
            wastage_percent=Decimal("10.00"),
            machine_rate_per_hour_inr=Decimal("100.00"),
            electricity_rate_per_hour_inr=Decimal("15.00"),
            depreciation_rate_per_hour_inr=Decimal("25.00"),
            finishing_per_unit_inr=Decimal("20.00"),
            labour_per_unit_inr=Decimal("30.00"),
            packaging_per_unit_inr=Decimal("10.00"),
            markup_percent=Decimal("20.00"),
            minimum_charge_inr=Decimal("150.00"),
            gst_rate_percent=Decimal("18.00"),
            shipping_inr=Decimal("60.00"),
        )
    )
    assert res.material_cost_inr == Decimal("110.00")
    assert res.machine_cost_inr == Decimal("200.00")
    assert res.electricity_cost_inr == Decimal("30.00")
    assert res.depreciation_cost_inr == Decimal("50.00")
    assert res.finishing_cost_inr == Decimal("20.00")
    assert res.labour_cost_inr == Decimal("30.00")
    assert res.packaging_cost_inr == Decimal("10.00")
    assert res.unit_cost_inr == Decimal("450.00")
    assert res.unit_price_before_discount_inr == Decimal("540.00")
    assert res.unit_price_inr == Decimal("540.00")
    assert res.line_total_inr == Decimal("1080.00")
    assert res.minimum_charge_applied is False
    assert res.subtotal_inr == Decimal("1080.00")
    assert res.gst_amount_inr == Decimal("194.40")
    assert res.shipping_inr == Decimal("60.00")
    assert res.total_inr == Decimal("1334.40")

    # Documented ROUND_HALF_UP rounding rule
    assert round_inr(Decimal("10.005")) == Decimal("10.01")
    assert round_inr(Decimal("10.004")) == Decimal("10.00")


def test_minimum_charge_and_quantity_breaks():
    breaks = (
        QuantityBreakRule(min_quantity=5, discount_percent=Decimal("10.00")),
        QuantityBreakRule(min_quantity=10, discount_percent=Decimal("20.00")),
    )
    base_kwargs = dict(
        grams=Decimal("10"),
        hours=Decimal("0.5"),
        rate_per_gram_inr=Decimal("2.00"),
        wastage_percent=Decimal("0.00"),
        machine_rate_per_hour_inr=Decimal("40.00"),
        electricity_rate_per_hour_inr=Decimal("0.00"),
        depreciation_rate_per_hour_inr=Decimal("0.00"),
        finishing_per_unit_inr=Decimal("0.00"),
        labour_per_unit_inr=Decimal("0.00"),
        packaging_per_unit_inr=Decimal("0.00"),
        markup_percent=Decimal("25.00"),  # unit_cost=40 -> unit_price=50
        minimum_charge_inr=Decimal("120.00"),
        gst_rate_percent=Decimal("18.00"),
        quantity_breaks=breaks,
    )

    q1 = calculate_print_price(PricingInputs(quantity=1, **base_kwargs))
    assert q1.line_total_inr == Decimal("50.00")
    assert q1.minimum_charge_applied is True
    assert q1.subtotal_inr == Decimal("120.00")

    q5 = calculate_print_price(PricingInputs(quantity=5, **base_kwargs))
    assert q5.quantity_discount_percent == Decimal("10.00")
    assert q5.unit_price_inr == Decimal("45.00")
    assert q5.line_total_inr == Decimal("225.00")
    assert q5.minimum_charge_applied is False


def test_rough_estimator_labels_and_inputs():
    est = estimate_rough_weight_and_time(
        volume_cm3=Decimal("20.0"),
        density_g_per_cm3=Decimal("1.24"),
        infill_percent=20,
        infill_shell_factor=Decimal("0.25"),
        throughput_cm3_per_hour=Decimal("10.0"),
    )
    # effective_fill = 0.25 + 0.75 * 0.20 = 0.40 -> eff_vol = 8.0 cm3
    assert est.is_rough_estimate is True
    assert "rough estimate" in est.estimate_label.lower()
    assert est.estimated_grams == Decimal("9.9200")
    assert est.estimated_hours == Decimal("0.8000")
    assert est.inputs_used["volume_cm3"] == "20.0"


def test_property_price_never_decreases_as_weight_time_or_quantity_increases():
    breaks = (
        QuantityBreakRule(min_quantity=5, discount_percent=Decimal("15.00")),
        QuantityBreakRule(min_quantity=10, discount_percent=Decimal("30.00")),
    )
    weights = [Decimal("1"), Decimal("10"), Decimal("25.5"), Decimal("100")]
    times = [Decimal("0.1"), Decimal("1.0"), Decimal("3.5"), Decimal("12.0")]
    quantities = [1, 2, 4, 5, 6, 9, 10, 11, 25]

    for q in quantities:
        for t in times:
            prev_total = Decimal("0.00")
            for w in weights:
                b = calculate_print_price(
                    PricingInputs(
                        grams=w,
                        hours=t,
                        quantity=q,
                        rate_per_gram_inr=Decimal("3.00"),
                        wastage_percent=Decimal("10.00"),
                        machine_rate_per_hour_inr=Decimal("80.00"),
                        electricity_rate_per_hour_inr=Decimal("10.00"),
                        depreciation_rate_per_hour_inr=Decimal("15.00"),
                        finishing_per_unit_inr=Decimal("10.00"),
                        labour_per_unit_inr=Decimal("20.00"),
                        packaging_per_unit_inr=Decimal("10.00"),
                        markup_percent=Decimal("25.00"),
                        minimum_charge_inr=Decimal("100.00"),
                        gst_rate_percent=Decimal("18.00"),
                        quantity_breaks=breaks,
                    )
                )
                assert b.total_inr >= prev_total
                prev_total = b.total_inr

    for w in weights:
        for t in times:
            prev_total = Decimal("0.00")
            for q in quantities:
                b = calculate_print_price(
                    PricingInputs(
                        grams=w,
                        hours=t,
                        quantity=q,
                        rate_per_gram_inr=Decimal("3.00"),
                        wastage_percent=Decimal("10.00"),
                        machine_rate_per_hour_inr=Decimal("80.00"),
                        electricity_rate_per_hour_inr=Decimal("10.00"),
                        depreciation_rate_per_hour_inr=Decimal("15.00"),
                        finishing_per_unit_inr=Decimal("10.00"),
                        labour_per_unit_inr=Decimal("20.00"),
                        packaging_per_unit_inr=Decimal("10.00"),
                        markup_percent=Decimal("25.00"),
                        minimum_charge_inr=Decimal("100.00"),
                        gst_rate_percent=Decimal("18.00"),
                        quantity_breaks=breaks,
                    )
                )
                assert b.total_inr >= prev_total
                prev_total = b.total_inr


@pytest.mark.django_db
def test_versioned_pricing_reproduces_old_quotes_and_admin_rbac():
    ensure_rbac_groups()
    customer = User.objects.create_user(email="pcust@example.com", password="StrongPassword123!")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    qm = User.objects.create_user(email="pqm@example.com", password="StrongPassword123!")
    qm.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))

    v1 = create_new_pricing_version(
        actor=qm,
        data={
            "notes": "Initial rates",
            "machine_rate_per_hour_inr": Decimal("100.00"),
            "wastage_percent": Decimal("10.00"),
            "markup_percent": Decimal("20.00"),
            "minimum_charge_inr": Decimal("50.00"),
            "gst_rate_percent": Decimal("18.00"),
            "material_rates": [
                {
                    "material_code": "pla",
                    "material_name": "PLA",
                    "density_g_per_cm3": Decimal("1.2400"),
                    "rate_per_gram_inr": Decimal("2.0000"),
                }
            ],
        },
    )
    assert v1.version == 1

    est_v1 = estimate_price(
        volume_cm3=Decimal("50"), material_code="pla", infill_percent=20, quantity=1
    )
    assert est_v1["pricing_version"] == 1

    # Admin publishes v2 with higher rate via API
    cust_client = APIClient()
    cust_client.force_authenticate(user=customer)
    assert cust_client.get("/api/v1/pricing/admin/versions/").status_code == 403

    qm_client = APIClient()
    qm_client.force_authenticate(user=qm)
    v2_res = qm_client.post(
        "/api/v1/pricing/admin/versions/",
        {
            "notes": "Rate increase",
            "machine_rate_per_hour_inr": "200.00",
            "wastage_percent": "10.00",
            "markup_percent": "20.00",
            "minimum_charge_inr": "50.00",
            "gst_rate_percent": "18.00",
            "material_rates": [
                {
                    "material_code": "pla",
                    "material_name": "PLA",
                    "density_g_per_cm3": "1.2400",
                    "rate_per_gram_inr": "4.0000",
                }
            ],
        },
        format="json",
    )
    assert v2_res.status_code == 201
    assert v2_res.json()["version"] == 2

    # Active estimate uses v2 (higher total), but specifying version=1 reproduces exact v1 price
    est_v2 = cust_client.post(
        "/api/v1/pricing/estimate/",
        {"volume_cm3": "50", "material_code": "pla", "infill_percent": 20, "quantity": 1},
        format="json",
    )
    assert est_v2.status_code == 200
    assert est_v2.json()["pricing_version"] == 2
    assert Decimal(est_v2.json()["breakdown"]["total_inr"]) > Decimal(
        est_v1["breakdown"]["total_inr"]
    )

    reproduced_v1 = cust_client.post(
        "/api/v1/pricing/estimate/",
        {
            "volume_cm3": "50",
            "material_code": "pla",
            "infill_percent": 20,
            "quantity": 1,
            "version": 1,
        },
        format="json",
    )
    assert reproduced_v1.status_code == 200
    assert reproduced_v1.json()["breakdown"]["total_inr"] == est_v1["breakdown"]["total_inr"]
    assert (
        AuditLog.objects.filter(model_name="pricing.PricingConfigVersion", action="create").count()
        == 2
    )
