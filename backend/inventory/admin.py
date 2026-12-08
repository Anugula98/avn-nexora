import csv
import io
from typing import Any

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import ActiveToggleMixin, CSVAdminMixin
from inventory.models import (
    GoodsReceipt,
    GoodsReceiptItem,
    InventoryAdjustment,
    InventoryBatch,
    InventoryLevel,
    InventoryMovement,
    InventoryReservation,
    InventoryTransfer,
    InventoryTransferItem,
    PurchaseOrder,
    PurchaseOrderItem,
    ReorderRule,
    SerialNumber,
    StockLevel,
    StockMovement,
    StockPolicy,
    StockReservation,
    Supplier,
    SupplierProduct,
    Warehouse,
    WarehouseLocation,
)
from inventory.services import adjust_stock
from inventory.wms_csv import import_wms_csv_text
from inventory.wms_services import approve_adjustment


@admin.register(Warehouse)
class WarehouseAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("name", "code", "warehouse_type", "city", "state", "is_default", "is_active")
    list_filter = ("warehouse_type", "is_default", "is_active", "state")
    search_fields = ("name", "code", "city", "pin_code")
    csv_columns = [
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
    csv_sample_row = [
        "AVN-WH-001",
        "AVN Nexora Main Warehouse",
        "warehouse",
        "",
        "Bengaluru",
        "Karnataka",
        "560001",
        "IN",
        "",
        "",
        "",
        "true",
        "true",
    ]
    csv_filename_prefix = "warehouses"

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("warehouses", csv_text, actor=request.user)


@admin.register(Supplier)
class SupplierAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("code", "name", "gstin", "lead_time_days", "status", "is_active")
    list_filter = ("status", "is_active")
    search_fields = ("code", "name", "legal_name", "email", "gstin")
    csv_columns = [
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
    csv_sample_row = [
        "SUP-001",
        "Sample Supplier",
        "Sample Supplier Pvt Ltd",
        "",
        "",
        "",
        "",
        "Net 30",
        "7",
        "pending",
        "true",
    ]
    csv_filename_prefix = "suppliers"

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("suppliers", csv_text, actor=request.user)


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
class StockMovementAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("variant_id", "warehouse", "movement_type", "quantity_delta", "reference_id")
    list_filter = ("movement_type", "warehouse")
    search_fields = ("reference_id", "reason")


@admin.register(StockReservation)
class StockReservationAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("variant_id", "warehouse", "owner_key", "quantity", "expires_at", "status")
    list_filter = ("status", "warehouse")
    search_fields = ("owner_key",)


@admin.register(WarehouseLocation)
class WarehouseLocationAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("warehouse", "code", "name", "location_type", "is_sellable", "is_active")
    list_filter = ("warehouse", "location_type", "is_sellable", "is_active")
    search_fields = ("code", "name", "warehouse__code")

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("warehouse_locations", csv_text, actor=request.user)


@admin.register(StockPolicy)
class StockPolicyAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "code",
        "name",
        "fulfillment_method",
        "batch_tracking_enabled",
        "serial_tracking_enabled",
        "is_active",
    )
    list_filter = ("fulfillment_method", "is_active")
    search_fields = ("code", "name")

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("stock_policies", csv_text, actor=request.user)


@admin.register(InventoryLevel)
class InventoryLevelAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "variant_id",
        "warehouse",
        "warehouse_location",
        "quantity_on_hand",
        "quantity_reserved",
        "quantity_allocated",
        "quantity_damaged",
        "quantity_quarantine",
    )
    list_filter = ("warehouse", "stock_policy")
    search_fields = ("variant_id", "warehouse__code")

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("inventory_levels", csv_text, actor=request.user)


@admin.register(InventoryBatch)
class InventoryBatchAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "batch_number",
        "variant_id",
        "warehouse",
        "quantity",
        "expiry_date",
        "quality_status",
        "is_active",
    )
    list_filter = ("warehouse", "quality_status", "is_active")
    search_fields = ("batch_number", "variant_id")

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("inventory_batches", csv_text, actor=request.user)


@admin.register(SerialNumber)
class SerialNumberAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("serial_number", "variant_id", "warehouse", "status", "created_at")
    list_filter = ("warehouse", "status")
    search_fields = ("serial_number", "variant_id")

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("serial_numbers", csv_text, actor=request.user)


@admin.register(InventoryMovement)
class InventoryMovementAdmin(ModelAdmin):
    list_display = (
        "variant_id",
        "warehouse",
        "movement_type",
        "quantity",
        "reference_type",
        "reference_id",
        "created_at",
    )
    list_filter = ("movement_type", "warehouse")
    search_fields = ("variant_id", "reference_id", "idempotency_key")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(InventoryReservation)
class InventoryReservationAdmin(ModelAdmin):
    list_display = ("variant_id", "warehouse", "quantity", "status", "expires_at")
    list_filter = ("status", "warehouse")


@admin.register(InventoryAdjustment)
class InventoryAdjustmentAdmin(ModelAdmin):
    list_display = (
        "variant_id",
        "warehouse",
        "adjustment_type",
        "quantity",
        "status",
        "created_at",
    )
    list_filter = ("status", "warehouse")
    actions = ["approve_selected_adjustments"]

    @admin.action(description="Approve selected stock adjustments")
    def approve_selected_adjustments(
        self, request: HttpRequest, queryset: QuerySet[InventoryAdjustment]
    ) -> None:
        count = 0
        for adj in queryset.filter(status=InventoryAdjustment.STATUS_PENDING):
            approve_adjustment(adj, actor=request.user)
            count += 1
        messages.success(request, f"Approved {count} adjustment(s).")


class InventoryTransferItemInline(TabularInline):
    model = InventoryTransferItem
    extra = 1


@admin.register(InventoryTransfer)
class InventoryTransferAdmin(ModelAdmin):
    inlines = [InventoryTransferItemInline]
    list_display = (
        "transfer_number",
        "source_warehouse",
        "destination_warehouse",
        "status",
        "created_at",
    )
    list_filter = ("status",)


@admin.register(ReorderRule)
class ReorderRuleAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "variant_id",
        "warehouse",
        "reorder_point",
        "reorder_quantity",
        "safety_stock",
        "auto_replenishment_enabled",
        "is_active",
    )
    list_filter = ("warehouse", "is_active")

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("reorder_rules", csv_text, actor=request.user)


@admin.register(SupplierProduct)
class SupplierProductAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "supplier",
        "variant_id",
        "supplier_sku",
        "procurement_price",
        "minimum_order_quantity",
        "is_preferred",
        "is_active",
    )
    list_filter = ("supplier", "is_preferred", "is_active")

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("supplier_products", csv_text, actor=request.user)


class PurchaseOrderItemInline(TabularInline):
    model = PurchaseOrderItem
    extra = 1


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(ModelAdmin):
    inlines = [PurchaseOrderItemInline]
    list_display = (
        "purchase_order_number",
        "supplier",
        "warehouse",
        "total_amount",
        "status",
        "order_date",
    )
    list_filter = ("status", "warehouse")


class GoodsReceiptItemInline(TabularInline):
    model = GoodsReceiptItem
    extra = 0


@admin.register(GoodsReceipt)
class GoodsReceiptAdmin(ModelAdmin):
    inlines = [GoodsReceiptItemInline]
    list_display = (
        "receipt_number",
        "purchase_order",
        "warehouse",
        "received_date",
        "quality_status",
        "status",
    )
    list_filter = ("status", "quality_status", "warehouse")
