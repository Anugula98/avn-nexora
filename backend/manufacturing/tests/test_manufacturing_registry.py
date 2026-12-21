from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.rbac import (
    ROLE_CUSTOMER,
    ROLE_MANUFACTURING_OPERATOR,
    ROLE_PRODUCT_MANAGER,
    ROLE_QUOTATION_MANAGER,
    ROLE_SUPER_ADMIN,
    ensure_rbac_groups,
)
from audit.models import AuditLog
from catalog.models import Brand, Category, Product, ProductVariant
from inventory.models import InventoryLevel, InventoryMovement, Warehouse
from manufacturing.models import Printer, Spool
from manufacturing.tasks import check_printer_maintenance_reminders_task

User = get_user_model()


@pytest.mark.django_db
def test_h2d_seeded_without_assumed_specs_and_rbac_enforced():
    ensure_rbac_groups()

    h2d = Printer.objects.get(name="Bambu Lab H2D")
    assert h2d.build_volume_x_mm == 0
    assert h2d.nozzle_sizes_mm == []
    assert h2d.supported_materials == []
    assert h2d.status == Printer.STATUS_OFFLINE

    customer = User.objects.create_user(email="mcust@example.com", password="StrongPassword123!")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    pm = User.objects.create_user(email="mpm@example.com", password="StrongPassword123!")
    pm.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
    qm = User.objects.create_user(email="mqm@example.com", password="StrongPassword123!")
    qm.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))
    op = User.objects.create_user(email="mop@example.com", password="StrongPassword123!")
    op.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))
    sa = User.objects.create_user(email="msa@example.com", password="StrongPassword123!")
    sa.groups.add(Group.objects.get(name=ROLE_SUPER_ADMIN))

    for non_mfg in (customer, pm, qm):
        c = APIClient()
        c.force_authenticate(user=non_mfg)
        assert c.get("/api/v1/manufacturing/printers/").status_code == 403
        assert (
            c.patch(
                f"/api/v1/manufacturing/printers/{h2d.id}/",
                {"status": Printer.STATUS_AVAILABLE},
                format="json",
            ).status_code
            == 403
        )

    # Super Admin fills in H2D specs and brings it online
    sa_client = APIClient()
    sa_client.force_authenticate(user=sa)
    patch_res = sa_client.patch(
        f"/api/v1/manufacturing/printers/{h2d.id}/",
        {
            "build_volume_x_mm": 350,
            "build_volume_y_mm": 320,
            "build_volume_z_mm": 325,
            "nozzle_sizes_mm": ["0.4", "0.6"],
            "supported_materials": ["PLA", "PETG", "ABS"],
            "status": Printer.STATUS_AVAILABLE,
        },
        format="json",
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == Printer.STATUS_AVAILABLE

    # Manufacturing Operator can add a printer and change status
    op_client = APIClient()
    op_client.force_authenticate(user=op)
    create_res = op_client.post(
        "/api/v1/manufacturing/printers/",
        {
            "name": "Prusa MK4S #1",
            "model_name": "Prusa MK4S",
            "build_volume_x_mm": 250,
            "build_volume_y_mm": 210,
            "build_volume_z_mm": 220,
            "nozzle_sizes_mm": ["0.4"],
            "supported_materials": ["PLA", "PETG"],
            "status": Printer.STATUS_AVAILABLE,
        },
        format="json",
    )
    assert create_res.status_code == 201
    assert AuditLog.objects.filter(model_name="manufacturing.Printer").count() >= 2


@pytest.mark.django_db
def test_spool_links_to_inventory_and_maintenance_reminders(django_capture_on_commit_callbacks):
    ensure_rbac_groups()
    op = User.objects.create_user(email="op2@example.com", password="StrongPassword123!")
    op.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))

    brand = Brand.objects.create(name="eSUN", slug="esun")
    cat = Category.objects.create(name="Filaments", slug="filaments")
    prod = Product.objects.create(
        name="PLA+ Black",
        slug="pla-plus-black",
        product_type=Product.TYPE_FILAMENT,
        brand=brand,
        category=cat,
    )
    variant = ProductVariant.objects.create(
        product=prod,
        sku="ESUN-PLA-BLK-1KG",
        title="1kg",
        price_inr=Decimal("1200.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="39169090",
    )
    wh = Warehouse.objects.create(name="Pune Hub", code="PNQ-1")
    InventoryLevel.objects.create(
        variant_id=variant.pk,
        warehouse=wh,
        quantity_on_hand=5,
        quantity_reserved=0,
    )

    op_client = APIClient()
    op_client.force_authenticate(user=op)
    spool_res = op_client.post(
        "/api/v1/manufacturing/spools/",
        {
            "spool_code": "SPL-001",
            "material_code": "pla",
            "color_name": "Graphite Black",
            "starting_weight_g": "1000.00",
            "supplier_name": "eSUN India",
            "batch_number": "BATCH-2026-01",
            "inventory_variant_id": variant.pk,
            "inventory_warehouse_id": wh.pk,
        },
        format="json",
    )
    assert spool_res.status_code == 201
    spool_data = spool_res.json()
    assert spool_data["remaining_weight_g"] == "1000.00"
    assert spool_data["inventory_movement_id"] is not None
    assert InventoryLevel.objects.get(variant_id=variant.pk, warehouse=wh).quantity_on_hand == 4
    assert InventoryMovement.objects.filter(
        pk=spool_data["inventory_movement_id"], movement_type="manufacturing_consumption"
    ).exists()
    assert Spool.objects.filter(spool_code="SPL-001").exists()

    # Maintenance reminder fires when due date passes
    h2d = Printer.objects.get(name="Bambu Lab H2D")
    Printer.objects.filter(pk=h2d.pk).update(
        next_maintenance_due_at=timezone.now() - timedelta(hours=2),
        is_active=True,
    )
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        assert check_printer_maintenance_reminders_task() == 1
    assert len(mail.outbox) == 1
    assert "Bambu Lab H2D" in mail.outbox[0].subject

    # Logging maintenance resets reminder and schedules next due date
    log_res = op_client.post(
        f"/api/v1/manufacturing/printers/{h2d.id}/maintenance/",
        {"maintenance_type": "Nozzle & belt check", "notes": "Cleaned and lubricated"},
        format="json",
    )
    assert log_res.status_code == 201
    h2d.refresh_from_db()
    assert h2d.last_reminder_sent_at is None
    assert h2d.next_maintenance_due_at > timezone.now()
