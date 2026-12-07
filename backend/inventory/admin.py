import csv
import io

from django.contrib import admin
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from common.admin_mixins import CSVAdminMixin
from inventory.models import (
    StockLevel,
    StockMovement,
    StockReservation,
    Supplier,
    Warehouse,
)
from inventory.services import adjust_stock


@admin.register(Warehouse)
class WarehouseAdmin(ModelAdmin):
    list_display = ("name", "code", "city", "state", "pin_code", "is_active")
    list_filter = ("is_active", "state")
    search_fields = ("name", "code", "city", "pin_code")


@admin.register(Supplier)
class SupplierAdmin(ModelAdmin):
    list_display = ("name", "email", "phone", "gstin", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "email", "gstin")


@admin.register(StockLevel)
class StockLevelAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "variant_id",
        "warehouse",
        "supplier",
        "quantity_on_hand",
        "quantity_reserved",
        "reorder_threshold",
    )
    list_filter = ("warehouse",)
    actions = ["export_selected_csv"]
    actions_list = ["import_csv_action", "download_template_action", "export_all_csv_action"]
    csv_columns = [
        "warehouse_code",
        "variant_id",
        "quantity_delta",
        "reorder_threshold",
        "reason",
    ]
    csv_sample_row = ["BLR-01", "1", "25", "5", "Initial stock CSV import"]
    csv_filename_prefix = "inventory_stock"

    def get_csv_row(self, obj: StockLevel) -> list[str]:
        return [
            obj.warehouse.code,
            str(obj.variant_id),
            str(obj.quantity_on_hand),
            str(obj.reorder_threshold),
            "Snapshot export",
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        reader = csv.DictReader(io.StringIO(csv_text))
        count = 0
        errors: list[str] = []
        for idx, row in enumerate(reader, start=2):
            code = (row.get("warehouse_code") or "").strip()
            warehouse = Warehouse.objects.filter(code=code).first()
            if not warehouse:
                errors.append(f"Row {idx}: warehouse '{code}' not found.")
                continue
            try:
                variant_id = int((row.get("variant_id") or "").strip())
                delta = int((row.get("quantity_delta") or "0").strip())
                thresh_raw = (row.get("reorder_threshold") or "").strip()
                threshold = int(thresh_raw) if thresh_raw else None
            except ValueError:
                errors.append(f"Row {idx}: variant_id/quantity_delta must be integers.")
                continue
            try:
                adjust_stock(
                    variant_id=variant_id,
                    warehouse=warehouse,
                    quantity_delta=delta,
                    reorder_threshold=threshold,
                    reason=(row.get("reason") or "CSV stock import").strip(),
                    actor=request.user,
                )
                count += 1
            except Exception as exc:
                errors.append(f"Row {idx}: {exc}")
        return count, errors


@admin.register(StockMovement)
class StockMovementAdmin(ModelAdmin):
    list_display = ("variant_id", "warehouse", "movement_type", "quantity_delta", "reference_id")
    list_filter = ("movement_type", "warehouse")
    search_fields = ("reference_id", "reason")


@admin.register(StockReservation)
class StockReservationAdmin(ModelAdmin):
    list_display = ("variant_id", "warehouse", "owner_key", "quantity", "expires_at", "status")
    list_filter = ("status", "warehouse")
    search_fields = ("owner_key",)
