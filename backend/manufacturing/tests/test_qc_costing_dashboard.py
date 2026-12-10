from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CUSTOMER, ROLE_MANUFACTURING_OPERATOR, ensure_rbac_groups
from manufacturing.models import Printer, PrintJob
from orders.models import Order
from pricing.services import create_new_pricing_version
from quotations.models import QuoteRequest
from shipping.services import create_shipment_for_order

User = get_user_model()


@pytest.mark.django_db
def test_order_cannot_ship_until_qc_passes_and_rework_path():
    ensure_rbac_groups()
    cust = User.objects.create_user(email="qc_cust@example.com", password="StrongPassword123!")
    cust.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    op = User.objects.create_user(email="qc_op@example.com", password="StrongPassword123!")
    op.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))

    order = Order.objects.create(
        user_id=cust.pk,
        customer_email=cust.email,
        status=Order.STATUS_PAID,
        subtotal_inr=Decimal("1000.00"),
        tax_inr=Decimal("180.00"),
        total_inr=Decimal("1180.00"),
    )
    job = PrintJob.objects.create(
        order_id=order.pk,
        material_code="pla",
        status=PrintJob.STATUS_COMPLETED,
        actual_grams=Decimal("50.0000"),
        actual_time_hours=Decimal("2.0000"),
    )

    # Cannot ship while job is only 'completed' (before QC pass)
    with pytest.raises(ValidationError, match="passes quality inspection"):
        create_shipment_for_order(order_id=order.pk)

    op_client = APIClient()
    op_client.force_authenticate(user=op)

    # QC Fail triggers rework job and keeps shipping blocked
    fail_res = op_client.post(
        f"/api/v1/manufacturing/jobs/{job.id}/inspect/",
        {"passed": False, "notes": "Layer shift"},
        format="json",
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["inspection_passed"] is False
    rework_id = fail_res.json()["rework_job_id"]
    assert rework_id is not None

    with pytest.raises(ValidationError, match="passes quality inspection"):
        create_shipment_for_order(order_id=order.pk)

    # Complete rework job -> QC Pass -> Pack -> Handoff to Shipping
    rework_job = PrintJob.objects.get(id=rework_id)
    rework_job.status = PrintJob.STATUS_COMPLETED
    rework_job.actual_grams = Decimal("48.0000")
    rework_job.actual_time_hours = Decimal("1.5000")
    rework_job.completed_at = timezone.now()
    rework_job.due_at = timezone.now() + timedelta(days=1)
    rework_job.save()

    mail.outbox.clear()
    pass_res = op_client.post(
        f"/api/v1/manufacturing/jobs/{rework_job.id}/inspect/",
        {"passed": True, "checklist_results": {"dimensions": True}, "notes": "Clean surface"},
        format="json",
    )
    assert pass_res.status_code == 200
    assert pass_res.json()["job"]["status"] == PrintJob.STATUS_QC_PASSED

    pack_res = op_client.post(
        f"/api/v1/manufacturing/jobs/{rework_job.id}/pack/",
        {"package_weight_grams": 320, "dimensions_cm": "15x15x15"},
        format="json",
    )
    assert pack_res.status_code == 200
    assert pack_res.json()["status"] == PrintJob.STATUS_PACKED

    ship_res = op_client.post(f"/api/v1/manufacturing/orders/{order.pk}/ship/", {}, format="json")
    assert ship_res.status_code == 201
    assert ship_res.json()["awb_number"]

    # Customer-friendly status endpoint
    cust_client = APIClient()
    cust_client.force_authenticate(user=cust)
    status_res = cust_client.get(f"/api/v1/manufacturing/orders/{order.pk}/customer-status/")
    assert status_res.status_code == 200
    assert status_res.json()["jobs"][0]["customer_status"] == "Packed & Ready to Ship"


@pytest.mark.django_db
def test_margin_report_and_dashboard_match_manual_calculations():
    ensure_rbac_groups()
    op = User.objects.create_user(email="dash_op@example.com", password="StrongPassword123!")
    op.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))

    # Rates: material=3.00/g, machine=100+20+30=150/h, labour=50/unit
    create_new_pricing_version(
        actor=op,
        data={
            "machine_rate_per_hour_inr": Decimal("100.00"),
            "electricity_rate_per_hour_inr": Decimal("20.00"),
            "depreciation_rate_per_hour_inr": Decimal("30.00"),
            "labour_per_unit_inr": Decimal("50.00"),
            "material_rates": [
                {
                    "material_code": "pla",
                    "material_name": "PLA",
                    "density_g_per_cm3": Decimal("1.2400"),
                    "rate_per_gram_inr": Decimal("3.0000"),
                }
            ],
        },
    )

    order = Order.objects.create(
        user_id=op.pk,
        customer_email="buyer@example.com",
        status=Order.STATUS_PAID,
        subtotal_inr=Decimal("1000.00"),
        tax_inr=Decimal("180.00"),
        total_inr=Decimal("1180.00"),
    )
    import uuid

    QuoteRequest.objects.create(
        customer=op,
        customer_email="buyer@example.com",
        configuration_id=uuid.uuid4(),
        model_file_id=uuid.uuid4(),
        status=QuoteRequest.STATUS_PAID,
        final_subtotal_inr=Decimal("1000.00"),
        order_id=order.pk,
    )

    # Job used 100g (300.00) and 2.0h (300.00) + labour (50.00) = 650.00 actual cost
    # Margin = 1000.00 - 650.00 = 350.00 (35.00%)
    PrintJob.objects.create(
        order_id=order.pk,
        material_code="pla",
        status=PrintJob.STATUS_QC_PASSED,
        actual_grams=Decimal("100.0000"),
        actual_time_hours=Decimal("2.0000"),
        due_at=timezone.now() + timedelta(days=2),
        completed_at=timezone.now(),
    )
    Printer.objects.create(
        name="P1", model_name="H2D", status=Printer.STATUS_PRINTING, is_active=True
    )
    Printer.objects.create(
        name="P2", model_name="H2D", status=Printer.STATUS_AVAILABLE, is_active=True
    )

    client = APIClient()
    client.force_authenticate(user=op)
    margin = client.get(f"/api/v1/manufacturing/orders/{order.pk}/margin/").json()
    assert margin["quoted_subtotal_inr"] == "1000.00"
    assert margin["actual_material_cost_inr"] == "300.00"
    assert margin["actual_machine_cost_inr"] == "300.00"
    assert margin["actual_labour_cost_inr"] == "50.00"
    assert margin["total_actual_cost_inr"] == "650.00"
    assert margin["margin_inr"] == "350.00"
    assert margin["margin_percent"] == "35.00"

    dash = client.get("/api/v1/manufacturing/dashboard/").json()
    assert dash["printer_utilisation_percent"] == 50.0
    assert dash["on_time_delivery_percent"] == 100.0
    assert dash["total_material_used_grams"] == "100.00"
