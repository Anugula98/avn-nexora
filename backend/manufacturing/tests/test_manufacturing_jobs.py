from __future__ import annotations

import io
from datetime import timedelta
from decimal import Decimal

import pytest
import trimesh
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.rbac import (
    ROLE_CUSTOMER,
    ROLE_MANUFACTURING_OPERATOR,
    ROLE_QUOTATION_MANAGER,
    ensure_rbac_groups,
)
from integrations.payment import FakePaymentProvider
from manufacturing.models import Printer, PrintJob
from manufacturing.services import create_print_job_for_paid_order
from pricing.services import create_new_pricing_version
from printing.models import (
    ModelFile,
    PersonalisedOrder,
    PrintColor,
    PrintDeliveryOption,
    PrintFinishOption,
    PrintInfillOption,
    PrintLayerHeight,
    PrintMaterial,
)
from printing.services import (
    approve_personalised_design,
    create_personalised_order,
    upload_staff_design_preview,
)
from printing.storage import save_local_object
from printing.tasks import analyze_model_file
from quotations.services import (
    accept_quote,
    checkout_accepted_quote,
    send_manual_quote,
    submit_quote_request,
)

User = get_user_model()


@pytest.fixture
def tmp_private_storage(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private_storage"
    settings.CLOUDINARY_URL = ""
    settings.CLOUDINARY_CLOUD_NAME = ""
    settings.CLOUDINARY_API_KEY = ""
    settings.CLOUDINARY_API_SECRET = ""
    return settings.PRIVATE_STORAGE_ROOT


@pytest.mark.django_db
def test_paid_quote_creates_single_job_and_rejects_incompatible_printers(
    tmp_private_storage, settings
):
    settings.PAYMENT_PROVIDER = "fake"
    ensure_rbac_groups()
    call_command("seed_printing_options")

    cust = User.objects.create_user(email="jcust@example.com", password="StrongPassword123!")
    cust.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    qm = User.objects.create_user(email="jqm@example.com", password="StrongPassword123!")
    qm.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))
    op = User.objects.create_user(email="jop@example.com", password="StrongPassword123!")
    op.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))

    create_new_pricing_version(
        actor=qm,
        data={
            "machine_rate_per_hour_inr": Decimal("100.00"),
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

    cube = trimesh.creation.box(extents=[200.0, 200.0, 200.0])
    payload = bytes(cube.export(file_type="stl"))
    key = f"printing/models/user-{cust.pk}/big.stl"
    save_local_object(key, payload)
    mf = ModelFile.objects.create(
        owner=cust,
        original_name="big.stl",
        size_bytes=len(payload),
        format=ModelFile.FORMAT_STL,
        storage_key=key,
        status=ModelFile.STATUS_UPLOADED,
    )
    analyze_model_file(str(mf.id))

    pla = PrintMaterial.objects.get(code="pla")
    color = PrintColor.objects.filter(materials=pla).first()
    lh = PrintLayerHeight.objects.filter(materials=pla).first()
    infill = PrintInfillOption.objects.filter(materials=pla).first()
    finish = PrintFinishOption.objects.filter(materials=pla).first()
    delivery = PrintDeliveryOption.objects.first()

    cust_client = APIClient()
    cust_client.force_authenticate(user=cust)
    cfg_id = cust_client.post(
        f"/api/v1/printing/files/{mf.id}/configure/",
        {
            "material_id": pla.id,
            "color_id": color.id,
            "layer_height_id": lh.id,
            "infill_id": infill.id,
            "finish_id": finish.id,
            "delivery_option_id": delivery.id,
            "quantity": 1,
            "scale_percent": 100,
        },
        format="json",
    ).json()["id"]

    quote = submit_quote_request(user=cust, configuration_id=cfg_id)
    send_manual_quote(quote=quote, actor=qm, final_subtotal_inr=Decimal("800.00"))
    accept_quote(quote=quote, user=cust)
    checkout = checkout_accepted_quote(
        quote=quote,
        user=cust,
        address_data={
            "recipient_name": "Rohan",
            "phone": "9876543210",
            "line1": "12 MG Road",
            "city": "Pune",
            "state": "Maharashtra",
            "pin_code": "411001",
        },
    )
    pay_order_id = checkout["payment"]["provider_order_id"]
    sig = FakePaymentProvider().sign_payment(pay_order_id, "pay_job_1")
    assert (
        cust_client.post(
            "/api/v1/payments/verify/",
            {
                "provider_order_id": pay_order_id,
                "provider_payment_id": "pay_job_1",
                "signature": sig,
            },
            format="json",
        ).status_code
        == 200
    )

    # Paid order created exactly 1 PrintJob; calling again cannot duplicate it
    assert PrintJob.objects.filter(quote_id=quote.id).count() == 1
    job = PrintJob.objects.get(quote_id=quote.id)
    dup = create_print_job_for_paid_order(order_id=checkout["order_id"])
    assert dup is not None and dup.id == job.id
    assert PrintJob.objects.filter(quote_id=quote.id).count() == 1

    # Incompatible printers rejected (wrong material or too small build volume)
    small_printer = Printer.objects.create(
        name="Mini Printer",
        model_name="Mini",
        build_volume_x_mm=120,
        build_volume_y_mm=120,
        build_volume_z_mm=120,
        supported_materials=["pla"],
        status=Printer.STATUS_AVAILABLE,
    )
    resin_printer = Printer.objects.create(
        name="Resin Large",
        model_name="SLA",
        build_volume_x_mm=300,
        build_volume_y_mm=300,
        build_volume_z_mm=300,
        supported_materials=["standard-resin"],
        status=Printer.STATUS_AVAILABLE,
    )
    h2d = Printer.objects.get(name="Bambu Lab H2D")
    h2d.build_volume_x_mm = 350
    h2d.build_volume_y_mm = 320
    h2d.build_volume_z_mm = 325
    h2d.supported_materials = ["pla", "petg"]
    h2d.status = Printer.STATUS_AVAILABLE
    h2d.save()

    op_client = APIClient()
    op_client.force_authenticate(user=op)
    assert (
        op_client.post(
            f"/api/v1/manufacturing/jobs/{job.id}/assign/",
            {"printer_id": str(small_printer.id)},
            format="json",
        ).status_code
        == 400
    )
    assert (
        op_client.post(
            f"/api/v1/manufacturing/jobs/{job.id}/assign/",
            {"printer_id": str(resin_printer.id)},
            format="json",
        ).status_code
        == 400
    )

    assign_res = op_client.post(
        f"/api/v1/manufacturing/jobs/{job.id}/assign/",
        {"printer_id": str(h2d.id), "operator_id": op.pk},
        format="json",
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["status"] == PrintJob.STATUS_ASSIGNED


@pytest.mark.django_db
def test_queue_ordering_and_personalised_approval_gate(tmp_private_storage):
    ensure_rbac_groups()
    call_command("seed_printing_options")

    cust = User.objects.create_user(email="pcust4b@example.com", password="StrongPassword123!")
    staff = User.objects.create_user(email="pstaff4b@example.com", password="StrongPassword123!")
    staff.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))
    op = User.objects.create_user(email="pop4b@example.com", password="StrongPassword123!")
    op.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))

    op_client = APIClient()
    op_client.force_authenticate(user=op)

    # Personalised job blocked until 3F design approval
    p_order = create_personalised_order(
        user=cust,
        product_type_code="statues",
        custom_text="Trophy",
    )
    assert (
        op_client.post(f"/api/v1/manufacturing/jobs/from-personalised/{p_order.id}/").status_code
        == 400
    )

    buf = io.BytesIO()
    Image.new("RGB", (16, 16), color=(0, 0, 0)).save(buf, format="PNG")
    upload_staff_design_preview(
        order=p_order,
        staff_user=staff,
        original_name="prev.png",
        payload=buf.getvalue(),
    )
    p_order.refresh_from_db()
    approve_personalised_design(order=p_order, user=cust)
    p_order.refresh_from_db()
    assert p_order.status == PersonalisedOrder.STATUS_APPROVED

    p_job_res = op_client.post(
        f"/api/v1/manufacturing/jobs/from-personalised/{p_order.id}/",
        {"priority": 1},
        format="json",
    )
    assert p_job_res.status_code == 201

    # Queue ordering: priority ASC, then due_at ASC
    now = timezone.now()
    j_low = PrintJob.objects.create(material_code="pla", priority=5, due_at=now + timedelta(days=1))
    j_med_late = PrintJob.objects.create(
        material_code="pla", priority=3, due_at=now + timedelta(days=4)
    )
    j_med_early = PrintJob.objects.create(
        material_code="pla", priority=3, due_at=now + timedelta(days=2)
    )

    queue_res = op_client.get("/api/v1/manufacturing/jobs/")
    assert queue_res.status_code == 200
    ids = [item["id"] for item in queue_res.json()]
    assert ids.index(p_job_res.json()["id"]) < ids.index(str(j_med_early.id))
    assert ids.index(str(j_med_early.id)) < ids.index(str(j_med_late.id))
    assert ids.index(str(j_med_late.id)) < ids.index(str(j_low.id))
