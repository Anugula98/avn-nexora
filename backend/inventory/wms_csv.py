from __future__ import annotations

import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError

from catalog.services import get_variant_id_by_sku, get_variant_sku_map
from inventory.models import (
    InventoryBatch,
    InventoryLevel,
    ReorderRule,
    SerialNumber,
    StockPolicy,
    Supplier,
    SupplierProduct,
    Warehouse,
    WarehouseLocation,
)
from inventory.wms_services import record_opening_stock, record_stock_recount

VALID_WMS_CSV_TYPES = {
    "warehouses",
    "warehouse_locations",
    "stock_policies",
    "suppliers",
    "supplier_products",
    "inventory_levels",
    "inventory_batches",
    "serial_numbers",
    "reorder_rules",
}


def _parse_bool(raw: Any, default: bool = False) -> bool:
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "y"}


def _parse_date(raw: Any) -> date | None:
    text = str(raw or "").strip()
    return date.fromisoformat(text) if text else None


def _parse_decimal(raw: Any, default: str = "") -> Decimal | None:
    text = str(raw or "").strip()
    if not text:
        return Decimal(default) if default != "" else None
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal '{text}'.") from exc


def import_wms_csv_row(dataset_type: str, row: dict[str, Any], *, actor: Any = None) -> bool:
    if dataset_type == "warehouses":
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        if not code or not name:
            raise ValueError("code and name are required.")
        Warehouse.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "warehouse_type": (row.get("warehouse_type") or "warehouse").strip(),
                "address": (row.get("address") or "").strip(),
                "city": (row.get("city") or "Bengaluru").strip(),
                "state": (row.get("state") or "Karnataka").strip(),
                "pin_code": (row.get("pin_code") or row.get("postal_code") or "560001").strip()[:6],
                "postal_code": (row.get("postal_code") or "").strip(),
                "country_code": (row.get("country_code") or "IN").strip().upper(),
                "contact_name": (row.get("contact_name") or "").strip(),
                "contact_number": (row.get("contact_number") or "").strip(),
                "email": (row.get("email") or "").strip(),
                "is_default": _parse_bool(row.get("is_default"), False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "warehouse_locations":
        wh_code = (row.get("warehouse_code") or "").strip()
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        wh = Warehouse.objects.filter(code=wh_code).first()
        if wh is None:
            raise ValueError(f"Unknown warehouse_code '{wh_code}'.")
        parent = None
        if p_code := (row.get("parent_location_code") or "").strip():
            parent = WarehouseLocation.objects.filter(warehouse=wh, code=p_code).first()
        cap_raw = (row.get("capacity") or "").strip()
        WarehouseLocation.objects.update_or_create(
            warehouse=wh,
            code=code,
            defaults={
                "name": name or code,
                "parent_location": parent,
                "location_type": (row.get("location_type") or "zone").strip(),
                "capacity": int(cap_raw) if cap_raw else None,
                "is_sellable": _parse_bool(row.get("is_sellable"), True),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "stock_policies":
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        if not code or not name:
            raise ValueError("code and name are required.")
        StockPolicy.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "tracking_method": (row.get("tracking_method") or "unit").strip(),
                "fulfillment_method": (row.get("fulfillment_method") or "ready_stock").strip(),
                "allow_backorder": _parse_bool(row.get("allow_backorder"), False),
                "allow_preorder": _parse_bool(row.get("allow_preorder"), False),
                "reservation_enabled": _parse_bool(row.get("reservation_enabled"), True),
                "batch_tracking_enabled": _parse_bool(row.get("batch_tracking_enabled"), False),
                "serial_tracking_enabled": _parse_bool(row.get("serial_tracking_enabled"), False),
                "expiry_tracking_enabled": _parse_bool(row.get("expiry_tracking_enabled"), False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "suppliers":
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        if not code or not name:
            raise ValueError("code and name are required.")
        Supplier.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "legal_name": (row.get("legal_name") or "").strip(),
                "gstin": (row.get("gstin") or "").strip().upper(),
                "contact_person": (row.get("contact_person") or "").strip(),
                "email": (row.get("email") or "").strip(),
                "phone": (row.get("phone") or "").strip(),
                "billing_address": (row.get("billing_address") or "").strip(),
                "shipping_address": (row.get("shipping_address") or "").strip(),
                "payment_terms": (row.get("payment_terms") or "").strip(),
                "lead_time_days": int((row.get("lead_time_days") or "7").strip()),
                "status": (row.get("status") or Supplier.STATUS_PENDING).strip(),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "supplier_products":
        sup_code = (row.get("supplier_code") or "").strip()
        sku = (row.get("variant_sku") or "").strip()
        supplier = Supplier.objects.filter(code=sup_code).first()
        if supplier is None:
            raise ValueError(f"Unknown supplier_code '{sup_code}'.")
        vid = get_variant_id_by_sku(sku)
        if vid is None:
            raise ValueError(f"Unknown variant_sku '{sku}'.")
        price = _parse_decimal(row.get("procurement_price"), default="0.00")
        assert price is not None
        SupplierProduct.objects.update_or_create(
            supplier=supplier,
            variant_id=vid,
            defaults={
                "supplier_sku": (row.get("supplier_sku") or "").strip(),
                "procurement_price": price,
                "currency_code": (row.get("currency_code") or "INR").strip().upper(),
                "minimum_order_quantity": int((row.get("minimum_order_quantity") or "1").strip()),
                "lead_time_days": int((row.get("lead_time_days") or "7").strip()),
                "is_preferred": _parse_bool(row.get("is_preferred"), False),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "inventory_levels":
        sku = (row.get("variant_sku") or "").strip()
        wh_code = (row.get("warehouse_code") or "").strip()
        loc_code = (row.get("location_code") or "").strip()
        vid = get_variant_id_by_sku(sku)
        if vid is None:
            raise ValueError(f"Unknown variant_sku '{sku}'.")
        wh = Warehouse.objects.filter(code=wh_code).first()
        if wh is None:
            raise ValueError(f"Unknown warehouse_code '{wh_code}'.")
        loc = (
            WarehouseLocation.objects.filter(warehouse=wh, code=loc_code).first()
            if loc_code
            else None
        )
        if loc_code and loc is None:
            raise ValueError(f"Unknown location_code '{loc_code}' in '{wh_code}'.")
        counted = (row.get("quantity_on_hand") or "").strip()
        if not counted:  # not counted yet; saving 0 would block the real count later
            return False
        qty = int(counted)
        idem_key = (
            (row.get("idempotency_key") or "").strip()
            or f"open-{wh.code}-{loc_code or 'root'}-{sku}"
        )
        level = record_opening_stock(
            variant_id=vid,
            warehouse=wh,
            location=loc,
            quantity=qty,
            idempotency_key=idem_key,
            actor=actor,
        )
        if pol_code := (row.get("stock_policy_code") or "").strip():
            pol = StockPolicy.objects.filter(code=pol_code).first()
            if pol is None:
                raise ValueError(f"Unknown stock_policy_code '{pol_code}'.")
            level.stock_policy = pol
            level.save(update_fields=["stock_policy"])
        return True

    if dataset_type == "stock_recount":  # admin only: the real totals after a count
        sku = (row.get("variant_sku") or "").strip()
        wh_code = (row.get("warehouse_code") or "").strip()
        count_ref = (row.get("count_ref") or "").strip()
        if "counted_quantity" not in row:
            raise ValueError("The counted_quantity column is missing. Use the recount sheet.")
        counted_total = _parse_decimal(row.get("counted_quantity"))
        if counted_total is None:  # not counted yet
            return False
        if counted_total != counted_total.to_integral_value():
            raise ValueError(f"counted_quantity must be a whole number, not '{counted_total}'.")
        vid = get_variant_id_by_sku(sku)
        if vid is None:
            raise ValueError(f"Unknown variant_sku '{sku}'.")
        wh = Warehouse.objects.filter(code=wh_code).first()
        if wh is None:
            raise ValueError(f"Unknown warehouse_code '{wh_code}'.")
        if not count_ref or len(count_ref) > 60:
            raise ValueError("count_ref is required (60 characters at most).")
        record_stock_recount(
            variant_id=vid,
            warehouse=wh,
            counted=int(counted_total),
            count_ref=count_ref,
            actor=actor,
        )
        return True

    if dataset_type == "inventory_batches":
        sku = (row.get("variant_sku") or "").strip()
        wh_code = (row.get("warehouse_code") or "").strip()
        batch_no = (row.get("batch_number") or "").strip()
        vid = get_variant_id_by_sku(sku)
        if vid is None:
            raise ValueError(f"Unknown variant_sku '{sku}'.")
        wh = Warehouse.objects.filter(code=wh_code).first()
        if wh is None:
            raise ValueError(f"Unknown warehouse_code '{wh_code}'.")
        if not batch_no:
            raise ValueError("batch_number is required.")
        loc = None
        if loc_code := (row.get("location_code") or "").strip():
            loc = WarehouseLocation.objects.filter(warehouse=wh, code=loc_code).first()
        sup = None
        if sup_code := (row.get("supplier_code") or "").strip():
            sup = Supplier.objects.filter(code=sup_code).first()
        InventoryBatch.objects.update_or_create(
            variant_id=vid,
            warehouse=wh,
            batch_number=batch_no,
            defaults={
                "warehouse_location": loc,
                "supplier": sup,
                "manufacturing_date": _parse_date(row.get("manufacturing_date")),
                "received_date": _parse_date(row.get("received_date")) or date.today(),
                "expiry_date": _parse_date(row.get("expiry_date")),
                "quantity": int((row.get("quantity") or "0").strip()),
                "quality_status": (
                    row.get("quality_status") or InventoryBatch.QUALITY_APPROVED
                ).strip(),
                "unit_cost": _parse_decimal(row.get("unit_cost")),
                "is_active": _parse_bool(row.get("is_active"), True),
            },
        )
        return True

    if dataset_type == "serial_numbers":
        sku = (row.get("variant_sku") or "").strip()
        wh_code = (row.get("warehouse_code") or "").strip()
        sn = (row.get("serial_number") or "").strip()
        vid = get_variant_id_by_sku(sku)
        if vid is None:
            raise ValueError(f"Unknown variant_sku '{sku}'.")
        wh = Warehouse.objects.filter(code=wh_code).first()
        if wh is None:
            raise ValueError(f"Unknown warehouse_code '{wh_code}'.")
        if not sn:
            raise ValueError("serial_number is required.")
        loc = None
        if loc_code := (row.get("location_code") or "").strip():
            loc = WarehouseLocation.objects.filter(warehouse=wh, code=loc_code).first()
        SerialNumber.objects.update_or_create(
            variant_id=vid,
            serial_number=sn,
            defaults={
                "warehouse": wh,
                "warehouse_location": loc,
                "warranty_start_date": _parse_date(row.get("warranty_start_date")),
                "warranty_end_date": _parse_date(row.get("warranty_end_date")),
                "status": (row.get("status") or SerialNumber.STATUS_IN_STOCK).strip(),
            },
        )
        return True

    # reorder_rules
    sku = (row.get("variant_sku") or "").strip()
    wh_code = (row.get("warehouse_code") or "").strip()
    vid = get_variant_id_by_sku(sku)
    if vid is None:
        raise ValueError(f"Unknown variant_sku '{sku}'.")
    wh = Warehouse.objects.filter(code=wh_code).first()
    if wh is None:
        raise ValueError(f"Unknown warehouse_code '{wh_code}'.")
    sup = None
    if sup_code := (row.get("preferred_supplier_code") or "").strip():
        sup = Supplier.objects.filter(code=sup_code).first()
    ReorderRule.objects.update_or_create(
        variant_id=vid,
        warehouse=wh,
        defaults={
            "minimum_stock": int((row.get("minimum_stock") or "0").strip()),
            "maximum_stock": int((row.get("maximum_stock") or "100").strip()),
            "reorder_point": int((row.get("reorder_point") or "5").strip()),
            "reorder_quantity": int((row.get("reorder_quantity") or "10").strip()),
            "safety_stock": int((row.get("safety_stock") or "2").strip()),
            "lead_time_days": int((row.get("lead_time_days") or "7").strip()),
            "preferred_supplier": sup,
            "auto_replenishment_enabled": _parse_bool(
                row.get("auto_replenishment_enabled"), False
            ),
            "is_active": _parse_bool(row.get("is_active"), True),
        },
    )
    return True


def import_wms_csv_text(
    dataset_type: str, csv_text: str, *, actor: Any = None
) -> tuple[int, list[str]]:
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return 0, ["CSV file has no headers."]
    processed = 0
    errors: list[str] = []
    for idx, row in enumerate(reader, start=2):
        try:
            if import_wms_csv_row(dataset_type, row, actor=actor):
                processed += 1
        except (ValidationError, ValueError, KeyError) as exc:
            msg = exc.messages[0] if isinstance(exc, ValidationError) else str(exc)
            errors.append(f"Row {idx}: {msg}")
    return processed, errors


def export_wms_csv_text(dataset_type: str) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    sku_map = get_variant_sku_map()

    if dataset_type == "warehouses":
        writer.writerow(
            [
                "code",
                "name",
                "warehouse_type",
                "address",
                "city",
                "state",
                "postal_code",
                "country_code",
                "contact_name",
                "contact_number",
                "email",
                "is_default",
                "is_active",
            ]
        )
        for w in Warehouse.objects.all():
            writer.writerow(
                [
                    w.code,
                    w.name,
                    w.warehouse_type,
                    w.address,
                    w.city,
                    w.state,
                    w.postal_code or w.pin_code,
                    w.country_code,
                    w.contact_name,
                    w.contact_number,
                    w.email,
                    w.is_default,
                    w.is_active,
                ]
            )
    elif dataset_type == "warehouse_locations":
        writer.writerow(
            [
                "warehouse_code",
                "parent_location_code",
                "code",
                "name",
                "location_type",
                "capacity",
                "is_sellable",
                "is_active",
            ]
        )
        for loc in WarehouseLocation.objects.select_related("warehouse", "parent_location"):
            writer.writerow(
                [
                    loc.warehouse.code,
                    loc.parent_location.code if loc.parent_location else "",
                    loc.code,
                    loc.name,
                    loc.location_type,
                    loc.capacity or "",
                    loc.is_sellable,
                    loc.is_active,
                ]
            )
    elif dataset_type == "stock_policies":
        writer.writerow(
            [
                "code",
                "name",
                "tracking_method",
                "fulfillment_method",
                "allow_backorder",
                "allow_preorder",
                "reservation_enabled",
                "batch_tracking_enabled",
                "serial_tracking_enabled",
                "expiry_tracking_enabled",
                "is_active",
            ]
        )
        for p in StockPolicy.objects.all():
            writer.writerow(
                [
                    p.code,
                    p.name,
                    p.tracking_method,
                    p.fulfillment_method,
                    p.allow_backorder,
                    p.allow_preorder,
                    p.reservation_enabled,
                    p.batch_tracking_enabled,
                    p.serial_tracking_enabled,
                    p.expiry_tracking_enabled,
                    p.is_active,
                ]
            )
    elif dataset_type == "suppliers":
        writer.writerow(
            [
                "code",
                "name",
                "legal_name",
                "gstin",
                "contact_person",
                "email",
                "phone",
                "payment_terms",
                "lead_time_days",
                "status",
                "is_active",
            ]
        )
        for s in Supplier.objects.all():
            writer.writerow(
                [
                    s.code,
                    s.name,
                    s.legal_name,
                    s.gstin,
                    s.contact_person,
                    s.email,
                    s.phone,
                    s.payment_terms,
                    s.lead_time_days,
                    s.status,
                    s.is_active,
                ]
            )
    elif dataset_type == "supplier_products":
        writer.writerow(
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
            ]
        )
        for sp in SupplierProduct.objects.select_related("supplier"):
            writer.writerow(
                [
                    sp.supplier.code,
                    sku_map.get(sp.variant_id, str(sp.variant_id)),
                    sp.supplier_sku,
                    sp.procurement_price,
                    sp.currency_code,
                    sp.minimum_order_quantity,
                    sp.lead_time_days,
                    sp.is_preferred,
                    sp.is_active,
                ]
            )
    elif dataset_type == "inventory_levels":
        writer.writerow(
            [
                "variant_sku",
                "warehouse_code",
                "location_code",
                "stock_policy_code",
                "quantity_on_hand",
                "idempotency_key",
            ]
        )
        for lv in InventoryLevel.objects.select_related(
            "warehouse", "warehouse_location", "stock_policy"
        ):
            writer.writerow(
                [
                    sku_map.get(lv.variant_id, str(lv.variant_id)),
                    lv.warehouse.code,
                    lv.warehouse_location.code if lv.warehouse_location else "",
                    lv.stock_policy.code if lv.stock_policy else "",
                    lv.quantity_on_hand,
                    "",
                ]
            )
    elif dataset_type == "inventory_batches":
        writer.writerow(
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
            ]
        )
        for b in InventoryBatch.objects.select_related(
            "warehouse", "warehouse_location", "supplier"
        ):
            writer.writerow(
                [
                    sku_map.get(b.variant_id, str(b.variant_id)),
                    b.warehouse.code,
                    b.warehouse_location.code if b.warehouse_location else "",
                    b.supplier.code if b.supplier else "",
                    b.batch_number,
                    b.manufacturing_date or "",
                    b.received_date,
                    b.expiry_date or "",
                    b.quantity,
                    b.quality_status,
                    b.unit_cost if b.unit_cost is not None else "",
                    b.is_active,
                ]
            )
    elif dataset_type == "serial_numbers":
        writer.writerow(
            [
                "variant_sku",
                "warehouse_code",
                "location_code",
                "serial_number",
                "warranty_start_date",
                "warranty_end_date",
                "status",
            ]
        )
        for sn in SerialNumber.objects.select_related("warehouse", "warehouse_location"):
            writer.writerow(
                [
                    sku_map.get(sn.variant_id, str(sn.variant_id)),
                    sn.warehouse.code,
                    sn.warehouse_location.code if sn.warehouse_location else "",
                    sn.serial_number,
                    sn.warranty_start_date or "",
                    sn.warranty_end_date or "",
                    sn.status,
                ]
            )
    else:
        writer.writerow(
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
            ]
        )
        for rr in ReorderRule.objects.select_related("warehouse", "preferred_supplier"):
            writer.writerow(
                [
                    sku_map.get(rr.variant_id, str(rr.variant_id)),
                    rr.warehouse.code,
                    rr.minimum_stock,
                    rr.maximum_stock,
                    rr.reorder_point,
                    rr.reorder_quantity,
                    rr.safety_stock,
                    rr.lead_time_days,
                    rr.preferred_supplier.code if rr.preferred_supplier else "",
                    rr.auto_replenishment_enabled,
                    rr.is_active,
                ]
            )
    return buf.getvalue()
