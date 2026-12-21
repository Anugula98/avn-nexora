from __future__ import annotations

import io
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from accounts.rbac import ROLE_MANUFACTURING_OPERATOR, ensure_rbac_groups
from audit.models import AuditLog
from common.flags import is_enabled
from manufacturing.models import Printer, PrintJob, Spool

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
def test_manual_operator_flow_spool_deduction_and_low_weight_alert(
    tmp_private_storage, django_capture_on_commit_callbacks
):
    ensure_rbac_groups()
    assert is_enabled("bambu_lab_connector") is False

    op = User.objects.create_user(email="op4c@example.com", password="StrongPassword123!")
    op.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))

    printer = Printer.objects.create(
        name="Manual Printer #1",
        model_name="Bambu Lab H2D",
        build_volume_x_mm=350,
        build_volume_y_mm=320,
        build_volume_z_mm=325,
        supported_materials=["pla"],
        status=Printer.STATUS_AVAILABLE,
    )
    spool = Spool.objects.create(
        spool_code="SPL-LOW-1",
        material_code="pla",
        color_name="Cyan",
        starting_weight_g=Decimal("200.00"),
        remaining_weight_g=Decimal("150.00"),
        low_weight_threshold_g=Decimal("100.00"),
    )
    job = PrintJob.objects.create(
        material_code="pla",
        color_name="Cyan",
        assigned_printer=printer,
        status=PrintJob.STATUS_ASSIGNED,
        estimated_grams=Decimal("60.0000"),
        estimated_time_hours=Decimal("1.5000"),
    )

    client = APIClient()
    client.force_authenticate(user=op)

    assert (
        client.post(
            f"/api/v1/manufacturing/jobs/{job.id}/start/",
            {"spool_id": str(spool.id)},
            format="json",
        ).status_code
        == 200
    )
    assert client.post(f"/api/v1/manufacturing/jobs/{job.id}/pause/").status_code == 200
    assert client.post(f"/api/v1/manufacturing/jobs/{job.id}/start/").status_code == 200

    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        comp_res = client.post(
            f"/api/v1/manufacturing/jobs/{job.id}/complete/",
            {
                "actual_grams": "60.0000",
                "actual_time_hours": "1.7500",
            },
            format="json",
        )
    assert comp_res.status_code == 200
    assert comp_res.json()["status"] == PrintJob.STATUS_COMPLETED
    assert comp_res.json()["low_spool_alert"] is True
    assert len(comp_res.json()["events"]) == 4

    spool.refresh_from_db()
    assert spool.remaining_weight_g == Decimal("90.00")
    assert len(mail.outbox) == 1
    assert "Low Spool Weight Alert" in mail.outbox[0].subject


@pytest.mark.django_db
def test_failed_print_records_waste_photo_and_creates_reprint(tmp_private_storage):
    ensure_rbac_groups()
    op = User.objects.create_user(email="opfail@example.com", password="StrongPassword123!")
    op.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))

    printer = Printer.objects.create(
        name="Manual Printer #2",
        model_name="Prusa MK4S",
        build_volume_x_mm=250,
        build_volume_y_mm=210,
        build_volume_z_mm=220,
        supported_materials=["pla"],
        status=Printer.STATUS_AVAILABLE,
    )
    spool = Spool.objects.create(
        spool_code="SPL-FAIL-1",
        material_code="pla",
        color_name="Black",
        starting_weight_g=Decimal("1000.00"),
        remaining_weight_g=Decimal("1000.00"),
        low_weight_threshold_g=Decimal("100.00"),
    )
    job = PrintJob.objects.create(
        material_code="pla",
        color_name="Black",
        assigned_printer=printer,
        assigned_spool=spool,
        status=PrintJob.STATUS_PRINTING,
    )

    buf = io.BytesIO()
    Image.new("RGB", (16, 16), color=(255, 0, 0)).save(buf, format="PNG")
    photo = SimpleUploadedFile("spaghetti.png", buf.getvalue(), content_type="image/png")

    client = APIClient()
    client.force_authenticate(user=op)
    fail_res = client.post(
        f"/api/v1/manufacturing/jobs/{job.id}/fail/",
        {
            "failure_reason": "Bed adhesion loss at layer 42",
            "wasted_grams": "35.5000",
            "photo": photo,
        },
        format="multipart",
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["status"] == PrintJob.STATUS_FAILED
    assert fail_res.json()["failure_reason"] == "Bed adhesion loss at layer 42"

    spool.refresh_from_db()
    assert spool.remaining_weight_g == Decimal("964.50")

    reprint_res = client.post(f"/api/v1/manufacturing/jobs/{job.id}/reprint/")
    assert reprint_res.status_code == 201
    assert reprint_res.json()["parent_job"] == str(job.id)
    assert reprint_res.json()["status"] == PrintJob.STATUS_QUEUED
    assert AuditLog.objects.filter(
        model_name="manufacturing.PrintJob", action="reprint_job"
    ).exists()
