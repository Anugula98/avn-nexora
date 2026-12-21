from __future__ import annotations

import csv
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_CUSTOMER, ROLE_INVENTORY_MANAGER, ensure_rbac_groups
from catalog.models import Brand, Category, Product, ProductVariant
from inventory import wms_services
from inventory.models import (
    InventoryAdjustment,
    InventoryBatch,
    InventoryLevel,
    InventoryMovement,
    InventoryTransfer,
    InventoryTransferItem,
    PurchaseOrder,
    PurchaseOrderItem,
    SerialNumber,
    StockPolicy,
    Supplier,
    Warehouse,
    WarehouseLocation,
)

pytestmark = pytest.mark.django_db


def _make_variant(sku: str = "WMS-TEST-SKU-1") -> ProductVariant:
    brand, _ = Brand.objects.get_or_create(slug="wms-brand", defaults={"name": "WMS Brand"})
    cat, _ = Category.objects.get_or_create(slug="wms-cat", defaults={"name": "WMS Cat"})
    product, _ = Product.objects.get_or_create(
        slug="wms-product",
        defaults={
            "name": "WMS Product",
            "product_type": "filament",
            "brand": brand,
            "category": cat,
        },
    )
    variant, _ = ProductVariant.objects.get_or_create(
        sku=sku,
        defaults={
            "product": product,
            "title": "1kg Black",
            "price_inr": Decimal("999.00"),
        },
    )
    return variant


def test_default_warehouse_locations_and_policies_seeded() -> None:
    wh = Warehouse.objects.get(code="AVN-WH-001")
    assert wh.is_active is True
    assert WarehouseLocation.objects.filter(warehouse=wh).count() == 13
    assert StockPolicy.objects.count() >= 5
    for code in [
        "ready-stock",
        "batch-tracked",
        "serial-tracked",
        "made-to-order",
        "service-capacity",
    ]:
        assert StockPolicy.objects.filter(code=code).exists()


def test_inventory_level_available_to_sell_and_non_negative_constraint() -> None:
    wh = Warehouse.objects.get(code="AVN-WH-001")
    variant = _make_variant("WMS-ATS-1")
    level = InventoryLevel.objects.create(
        variant_id=variant.pk,
        warehouse=wh,
        quantity_on_hand=20,
        quantity_reserved=4,
        quantity_allocated=3,
        quantity_damaged=2,
        quantity_quarantine=1,
    )
    assert level.available_to_sell == 10

    with pytest.raises((IntegrityError, ValidationError)):
        InventoryLevel.objects.create(
            variant_id=variant.pk + 999,
            warehouse=wh,
            quantity_on_hand=-1,
        )


def test_idempotent_opening_stock_and_immutable_ledger() -> None:
    wh = Warehouse.objects.get(code="AVN-WH-001")
    loc = WarehouseLocation.objects.get(warehouse=wh, code="FIL")
    variant = _make_variant("WMS-OPEN-1")

    lv1 = wms_services.record_opening_stock(
        variant_id=variant.pk,
        warehouse=wh,
        location=loc,
        quantity=25,
        idempotency_key="open-wms-open-1",
    )
    lv2 = wms_services.record_opening_stock(
        variant_id=variant.pk,
        warehouse=wh,
        location=loc,
        quantity=25,
        idempotency_key="open-wms-open-1",
    )
    assert lv1.pk == lv2.pk
    assert lv2.quantity_on_hand == 25
    assert InventoryMovement.objects.filter(idempotency_key="open-wms-open-1").count() == 1

    movement = InventoryMovement.objects.get(idempotency_key="open-wms-open-1")
    with pytest.raises(PermissionError):
        movement.notes = "tamper"
        movement.save()
    with pytest.raises(PermissionError):
        movement.delete()


def test_adjustment_approval_workflow() -> None:
    ensure_rbac_groups()
    mgr = User.objects.create_user(
        email="adjmgr@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    wh = Warehouse.objects.get(code="AVN-WH-001")
    variant = _make_variant("WMS-ADJ-1")

    adj = InventoryAdjustment.objects.create(
        warehouse=wh,
        variant_id=variant.pk,
        quantity=12,
        reason="cycle_count",
        requested_by=mgr,
    )
    # 12 units is above the self-approval limit (10): a second person approves (PROD-104).
    checker = User.objects.create_user(
        email="adjchecker@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    approved = wms_services.approve_adjustment(adj, actor=checker)
    assert approved.status == InventoryAdjustment.STATUS_APPROVED
    level = InventoryLevel.objects.get(variant_id=variant.pk, warehouse=wh, warehouse_location=None)
    assert level.quantity_on_hand == 12

    with pytest.raises(ValidationError):
        wms_services.approve_adjustment(approved, actor=mgr)

    neg_adj = InventoryAdjustment.objects.create(
        warehouse=wh,
        variant_id=variant.pk,
        quantity=-50,
        reason="shrinkage",
        requested_by=mgr,
    )
    with pytest.raises(ValidationError):
        wms_services.approve_adjustment(neg_adj, actor=mgr)


def test_transfer_dispatch_and_receive() -> None:
    mgr = User.objects.create_user(
        email="trmgr@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    wh1 = Warehouse.objects.get(code="AVN-WH-001")
    wh2 = Warehouse.objects.create(code="AVN-WH-002", name="Branch Hub", city="Pune", state="MH")
    variant = _make_variant("WMS-TR-1")

    wms_services.record_opening_stock(
        variant_id=variant.pk,
        warehouse=wh1,
        location=None,
        quantity=15,
        idempotency_key="open-tr-1",
    )

    transfer = InventoryTransfer.objects.create(
        transfer_number="TR-2026-001",
        source_warehouse=wh1,
        destination_warehouse=wh2,
        requested_by=mgr,
    )
    InventoryTransferItem.objects.create(
        inventory_transfer=transfer,
        variant_id=variant.pk,
        requested_quantity=6,
    )

    dispatched = wms_services.dispatch_transfer(transfer, actor=mgr)
    assert dispatched.status == InventoryTransfer.STATUS_IN_TRANSIT
    src_lv = InventoryLevel.objects.get(
        variant_id=variant.pk, warehouse=wh1, warehouse_location=None
    )
    dst_lv = InventoryLevel.objects.get(
        variant_id=variant.pk, warehouse=wh2, warehouse_location=None
    )
    assert src_lv.quantity_on_hand == 9
    assert dst_lv.quantity_in_transit == 6
    assert dst_lv.quantity_on_hand == 0

    received = wms_services.receive_transfer(dispatched, actor=mgr)
    assert received.status == InventoryTransfer.STATUS_RECEIVED
    dst_lv.refresh_from_db()
    assert dst_lv.quantity_in_transit == 0
    assert dst_lv.quantity_on_hand == 6


def test_po_partial_full_and_over_receipt_rejected() -> None:
    mgr = User.objects.create_user(
        email="pomgr@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    wh = Warehouse.objects.get(code="AVN-WH-001")
    supplier = Supplier.objects.create(code="SUP-TEST-01", name="Test Filament Supplier")
    variant = _make_variant("WMS-PO-1")

    po = PurchaseOrder.objects.create(
        purchase_order_number="PO-2026-001",
        supplier=supplier,
        warehouse=wh,
        order_date=date(2026, 12, 8),
        status=PurchaseOrder.STATUS_APPROVED,
        requested_by=mgr,
    )
    po_item = PurchaseOrderItem.objects.create(
        purchase_order=po,
        variant_id=variant.pk,
        ordered_quantity=10,
        unit_cost=Decimal("450.00"),
    )

    wms_services.receive_goods_against_po(
        po=po,
        receipt_number="GRN-2026-001",
        items_payload=[{"po_item_id": po_item.pk, "accepted_quantity": 4, "rejected_quantity": 0}],
        actor=mgr,
    )
    po.refresh_from_db()
    assert po.status == PurchaseOrder.STATUS_PARTIALLY_RECEIVED

    with pytest.raises(ValidationError):
        wms_services.receive_goods_against_po(
            po=po,
            receipt_number="GRN-2026-OVER",
            items_payload=[
                {"po_item_id": po_item.pk, "accepted_quantity": 7, "rejected_quantity": 0}
            ],
            actor=mgr,
        )

    wms_services.receive_goods_against_po(
        po=po,
        receipt_number="GRN-2026-002",
        items_payload=[{"po_item_id": po_item.pk, "accepted_quantity": 6, "rejected_quantity": 0}],
        actor=mgr,
    )
    po.refresh_from_db()
    assert po.status == PurchaseOrder.STATUS_RECEIVED


def test_serial_uniqueness_and_batch_valuation_reporting() -> None:
    wh = Warehouse.objects.get(code="AVN-WH-001")
    variant = _make_variant("WMS-SER-1")

    SerialNumber.objects.create(
        serial_number="SN-AVN-0001",
        variant_id=variant.pk,
        warehouse=wh,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        SerialNumber.objects.create(
            serial_number="SN-AVN-0001",
            variant_id=variant.pk,
            warehouse=wh,
        )

    InventoryBatch.objects.create(
        batch_number="BATCH-COSTED",
        variant_id=variant.pk,
        warehouse=wh,
        quantity=5,
        unit_cost=Decimal("300.00"),
    )
    InventoryBatch.objects.create(
        batch_number="BATCH-UNCOSTED",
        variant_id=variant.pk,
        warehouse=wh,
        quantity=3,
        unit_cost=None,
    )
    report = wms_services.get_inventory_reports()
    assert report["known_batch_valuation_inr"] == "1500.00"
    assert report["batches_missing_cost"] >= 1


def test_import_export_inventory_csv_all_9_types() -> None:
    variant = _make_variant("WMS-CSV-SKU")

    datasets: dict[str, tuple[list[str], list[list[str]]]] = {
        "warehouses": (
            [
                "code",
                "name",
                "warehouse_type",
                "address_line_1",
                "city",
                "state",
                "pin_code",
                "country",
                "is_default",
                "is_active",
            ],
            [
                [
                    "CSV-WH-01",
                    "CSV Warehouse",
                    "main",
                    "Plot 1",
                    "Hyderabad",
                    "TS",
                    "500001",
                    "IN",
                    "false",
                    "true",
                ]
            ],
        ),
        "warehouse_locations": (
            [
                "warehouse_code",
                "code",
                "name",
                "location_type",
                "capacity",
                "is_sellable",
                "is_active",
            ],
            [["CSV-WH-01", "BIN-A1", "Bin A1", "bin", "100", "true", "true"]],
        ),
        "stock_policies": (
            [
                "code",
                "name",
                "fulfillment_mode",
                "allow_backorder",
                "allow_preorder",
                "track_batches",
                "track_serials",
                "lead_time_days",
                "is_active",
            ],
            [
                [
                    "csv-policy",
                    "CSV Policy",
                    "ready_stock",
                    "false",
                    "false",
                    "false",
                    "false",
                    "2",
                    "true",
                ]
            ],
        ),
        "suppliers": (
            [
                "code",
                "name",
                "contact_name",
                "email",
                "phone",
                "city",
                "state",
                "gstin",
                "lead_time_days",
                "is_active",
            ],
            [
                [
                    "CSV-SUP-01",
                    "CSV Supplier",
                    "Ops",
                    "ops@example.com",
                    "9999999999",
                    "Pune",
                    "MH",
                    "",
                    "7",
                    "true",
                ]
            ],
        ),
        "supplier_products": (
            [
                "supplier_code",
                "variant_sku",
                "supplier_sku",
                "procurement_price",
                "currency_code",
                "minimum_order_quantity",
                "lead_time_days",
                "is_preferred",
                "is_active",
            ],
            [
                [
                    "CSV-SUP-01",
                    variant.sku,
                    "SUP-SKU-1",
                    "420.00",
                    "INR",
                    "5",
                    "7",
                    "true",
                    "true",
                ]
            ],
        ),
        "inventory_levels": (
            [
                "variant_sku",
                "warehouse_code",
                "location_code",
                "stock_policy_code",
                "quantity_on_hand",
                "idempotency_key",
            ],
            [[variant.sku, "CSV-WH-01", "BIN-A1", "csv-policy", "18", "csv-open-1"]],
        ),
        "inventory_batches": (
            [
                "variant_sku",
                "warehouse_code",
                "location_code",
                "supplier_code",
                "batch_number",
                "manufacturing_date",
                "received_date",
                "expiry_date",
                "quantity",
                "quality_status",
                "unit_cost",
                "is_active",
            ],
            [
                [
                    variant.sku,
                    "CSV-WH-01",
                    "BIN-A1",
                    "CSV-SUP-01",
                    "CSV-BATCH-1",
                    "",
                    "2026-04-01",
                    "2027-12-31",
                    "10",
                    "approved",
                    "400.00",
                    "true",
                ]
            ],
        ),
        "serial_numbers": (
            [
                "variant_sku",
                "warehouse_code",
                "location_code",
                "serial_number",
                "warranty_start_date",
                "warranty_end_date",
                "status",
            ],
            [[variant.sku, "CSV-WH-01", "BIN-A1", "CSV-SN-001", "", "", "in_stock"]],
        ),
        "reorder_rules": (
            [
                "variant_sku",
                "warehouse_code",
                "minimum_stock",
                "maximum_stock",
                "reorder_point",
                "reorder_quantity",
                "safety_stock",
                "lead_time_days",
                "preferred_supplier_code",
                "auto_replenishment_enabled",
                "is_active",
            ],
            [
                [
                    variant.sku,
                    "CSV-WH-01",
                    "3",
                    "50",
                    "5",
                    "20",
                    "2",
                    "7",
                    "CSV-SUP-01",
                    "false",
                    "true",
                ]
            ],
        ),
    }

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for dtype, (headers, rows) in datasets.items():
            fpath = tmp_dir / f"{dtype}.csv"
            with fpath.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(headers)
                writer.writerows(rows)

            call_command("import_inventory_csv", type=dtype, file=str(fpath), dry_run=True)
            call_command("import_inventory_csv", type=dtype, file=str(fpath))

            export_path = tmp_dir / f"export_{dtype}.csv"
            call_command("import_inventory_csv", type=dtype, export=True, file=str(export_path))
            assert export_path.exists() and export_path.stat().st_size > 0


def test_public_availability_and_rbac_admin_wms_apis() -> None:
    ensure_rbac_groups()
    cust = User.objects.create_user(
        email="wmscust@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    cust.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    mgr = User.objects.create_user(
        email="wmsmgr@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    mgr.groups.add(Group.objects.get(name=ROLE_INVENTORY_MANAGER))

    wh = Warehouse.objects.get(code="AVN-WH-001")
    variant = _make_variant("WMS-API-1")
    wms_services.record_opening_stock(
        variant_id=variant.pk,
        warehouse=wh,
        location=None,
        quantity=5,
        idempotency_key="open-api-1",
    )

    anon = APIClient()
    pub_resp = anon.get(f"/api/v1/inventory/availability/{variant.pk}/")
    assert pub_resp.status_code == 200
    assert pub_resp.json() == {"variant_id": variant.pk, "in_stock": True, "status": "in_stock"}

    c_client = APIClient()
    c_client.force_authenticate(user=cust)
    assert c_client.get("/api/v1/admin/inventory/levels/").status_code == 403
    assert c_client.get("/api/v1/admin/inventory/reports/").status_code == 403

    m_client = APIClient()
    m_client.force_authenticate(user=mgr)
    assert m_client.get("/api/v1/admin/inventory/levels/").status_code == 200
    assert m_client.get("/api/v1/admin/inventory/reports/").status_code == 200

    adj_resp = m_client.post(
        "/api/v1/admin/inventory/adjustments/",
        {
            "warehouse": wh.pk,
            "variant_id": variant.pk,
            "quantity": 3,
            "reason": "found_stock",
        },
        format="json",
    )
    assert adj_resp.status_code == 201
    adj_id = adj_resp.json()["id"]
    app_resp = m_client.post(f"/api/v1/admin/inventory/adjustments/{adj_id}/approve/")
    assert app_resp.status_code == 200
    assert app_resp.json()["status"] == "approved"


def test_generate_inventory_review_csvs_from_db() -> None:
    _make_variant("WMS-REV-1")
    with tempfile.TemporaryDirectory() as tmp:
        call_command("generate_inventory_review_csvs", output_dir=tmp)
        for fname in [
            "sku_policy_review.csv",
            "inventory_levels.csv",
            "reorder_rules.csv",
            "supplier_products.csv",
        ]:
            fpath = Path(tmp) / fname
            assert fpath.exists()
            with fpath.open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            assert any(r["variant_sku"] == "WMS-REV-1" for r in rows)
