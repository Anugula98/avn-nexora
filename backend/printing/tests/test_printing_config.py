from __future__ import annotations

import os
from decimal import Decimal
from unittest.mock import patch

import pytest
import trimesh
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import CommandError, call_command
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CUSTOMER, ROLE_QUOTATION_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from printing.models import (
    ModelConfiguration,
    ModelFile,
    PrintColor,
    PrintDeliveryOption,
    PrinterProfile,
    PrintFinishOption,
    PrintInfillOption,
    PrintLayerHeight,
    PrintMaterial,
)
from printing.storage import save_local_object
from printing.tasks import analyze_model_file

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
def test_seed_printing_options_and_production_guard():
    with patch.dict(os.environ, {"DJANGO_SETTINGS_MODULE": "config.settings.production"}):
        with pytest.raises(CommandError):
            call_command("seed_printing_options")

    call_command("seed_printing_options")
    assert PrintMaterial.objects.filter(code="pla").exists()
    assert PrinterProfile.objects.filter(name="Bambu Lab H2D").exists()


@pytest.mark.django_db
def test_configure_model_compatibility_scaling_and_rbac(tmp_private_storage):
    ensure_rbac_groups()
    call_command("seed_printing_options")

    customer = User.objects.create_user(email="cfgcust@example.com", password="StrongPassword123!")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    other = User.objects.create_user(email="cfgother@example.com", password="StrongPassword123!")
    qm = User.objects.create_user(email="cfgqm@example.com", password="StrongPassword123!")
    qm.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))

    client = APIClient()
    client.force_authenticate(user=customer)

    opts_res = client.get("/api/v1/printing/options/")
    assert opts_res.status_code == 200
    assert len(opts_res.json()["materials"]) >= 3

    cube = trimesh.creation.box(extents=[50.0, 50.0, 50.0])
    payload = bytes(cube.export(file_type="stl"))
    key = f"printing/models/user-{customer.pk}/part.stl"
    save_local_object(key, payload)
    mf = ModelFile.objects.create(
        owner=customer,
        original_name="part.stl",
        size_bytes=len(payload),
        format=ModelFile.FORMAT_STL,
        storage_key=key,
        status=ModelFile.STATUS_UPLOADED,
    )
    analyze_model_file(str(mf.id))

    pla = PrintMaterial.objects.get(code="pla")
    resin = PrintMaterial.objects.get(code="standard-resin")
    pla_color = PrintColor.objects.filter(materials=pla).first()
    pla_lh = PrintLayerHeight.objects.filter(materials=pla).first()
    resin_only_lh = PrintLayerHeight.objects.filter(materials=resin).exclude(materials=pla).first()
    pla_infill = PrintInfillOption.objects.filter(materials=pla).first()
    pla_finish = PrintFinishOption.objects.filter(materials=pla).first()
    delivery = PrintDeliveryOption.objects.first()

    # Incompatible layer height rejected
    bad_res = client.post(
        f"/api/v1/printing/files/{mf.id}/configure/",
        {
            "material_id": pla.id,
            "color_id": pla_color.id,
            "layer_height_id": resin_only_lh.id,
            "infill_id": pla_infill.id,
            "finish_id": pla_finish.id,
            "delivery_option_id": delivery.id,
            "quantity": 1,
            "scale_percent": 100,
        },
        format="json",
    )
    assert bad_res.status_code == 400
    assert "not compatible" in bad_res.json()["detail"]

    # Another user gets 403
    other_client = APIClient()
    other_client.force_authenticate(user=other)
    assert (
        other_client.post(
            f"/api/v1/printing/files/{mf.id}/configure/",
            {
                "material_id": pla.id,
                "color_id": pla_color.id,
                "layer_height_id": pla_lh.id,
                "infill_id": pla_infill.id,
                "finish_id": pla_finish.id,
                "delivery_option_id": delivery.id,
            },
            format="json",
        ).status_code
        == 403
    )

    # Scaled to 1000% (500x500x500 mm) -> exceeds Bambu Lab H2D (350x320x325)
    ok_res = client.post(
        f"/api/v1/printing/files/{mf.id}/configure/",
        {
            "material_id": pla.id,
            "color_id": pla_color.id,
            "layer_height_id": pla_lh.id,
            "infill_id": pla_infill.id,
            "finish_id": pla_finish.id,
            "delivery_option_id": delivery.id,
            "supports_enabled": True,
            "quantity": 2,
            "scale_percent": 1000,
        },
        format="json",
    )
    assert ok_res.status_code == 201
    cfg = ok_res.json()
    assert cfg["fits_any_printer"] is False
    assert cfg["scaled_dimensions_mm"] == {"x": 500.0, "y": 500.0, "z": 500.0}
    assert Decimal(cfg["scale_percent"]) == Decimal("1000.00")
    assert ModelConfiguration.objects.filter(id=cfg["id"]).exists()
    assert AuditLog.objects.filter(
        model_name="printing.ModelConfiguration",
        object_id=cfg["id"],
    ).exists()

    # Admin options RBAC check
    assert (
        client.post(
            "/api/v1/printing/admin/options/materials/",
            {"name": "Nylon", "code": "nylon"},
            format="json",
        ).status_code
        == 403
    )
    qm_client = APIClient()
    qm_client.force_authenticate(user=qm)
    assert (
        qm_client.post(
            "/api/v1/printing/admin/options/materials/",
            {"name": "Nylon", "code": "nylon"},
            format="json",
        ).status_code
        == 201
    )
