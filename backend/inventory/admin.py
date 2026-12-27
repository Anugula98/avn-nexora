from collections.abc import Callable
from typing import Any

from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from unfold.admin import ModelAdmin, TabularInline

from common.admin_links import SoftLinkMixin
from common.admin_mixins import ActiveToggleMixin, CSVAdminMixin
from common.admin_ops import LockedRecordsMixin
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
from inventory.services import low_stock_level_ids
from inventory.wms_csv import WMS_COLUMNS, import_wms_csv_text
from inventory.wms_services import (
    approve_adjustment,
    dispatch_transfer,
    receive_goods_against_po,
    receive_transfer,
)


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


def _still(obj: Any, status: str) -> bool:
    """False once a record has moved stock: it is history then, and the admin locks it."""
    return obj is None or obj.status == status


def _run_each(
    request: HttpRequest, queryset: QuerySet[Any], service: Callable[..., Any], done: str
) -> None:
    count = 0
    for obj in queryset:
        try:
            service(obj, actor=request.user)
            count += 1
        except ValidationError as exc:
            messages.error(request, f"{obj}: {'; '.join(exc.messages)}")
    if count:
        messages.success(request, done.format(count))


class _ViewOnlyAdmin(SoftLinkMixin, ModelAdmin):
    """Records that only the stock services write."""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(StockLevel)
class StockLevelAdmin(_ViewOnlyAdmin):
    """Legacy table, frozen by F1 (see inventory.services)."""

    list_display = (
        "variant_id",
        "warehouse",
        "supplier",
        "quantity_on_hand",
        "quantity_reserved",
        "reorder_threshold",
    )
    list_filter = ("warehouse",)


@admin.register(StockMovement)
class StockMovementAdmin(_ViewOnlyAdmin):
    """Legacy table, frozen by F1 (see inventory.services)."""

    list_display = ("variant_id", "warehouse", "movement_type", "quantity_delta", "reference_id")
    list_filter = ("movement_type", "warehouse")
    search_fields = ("reference_id", "reason")


@admin.register(StockReservation)
class StockReservationAdmin(_ViewOnlyAdmin):
    """Legacy table, frozen by F1 (see inventory.services)."""

    list_display = ("variant_id", "warehouse", "owner_key", "quantity", "expires_at", "status")
    list_filter = ("status", "warehouse")
    search_fields = ("owner_key",)


@admin.register(WarehouseLocation)
class WarehouseLocationAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("warehouse", "code", "name", "location_type", "is_sellable", "is_active")
    list_filter = ("warehouse", "location_type", "is_sellable", "is_active")
    search_fields = ("code", "name", "warehouse__code")

    template_columns = WMS_COLUMNS["warehouse_locations"]
    template_sample_row = ["AVN-WH-001", "", "A-01", "Shelf A-01", "shelf", "", "true", "true"]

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

    template_columns = WMS_COLUMNS["stock_policies"]
    template_sample_row = [
        "STANDARD",
        "Standard stock",
        "unit",
        "ready_stock",
        "false",
        "false",
        "true",
        "false",
        "false",
        "false",
        "true",
    ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("stock_policies", csv_text, actor=request.user)


class LowStockFilter(admin.SimpleListFilter):
    title = "stock"
    parameter_name = "stock"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [("low", "At or below the reorder point")]

    def queryset(
        self, request: HttpRequest, queryset: QuerySet[InventoryLevel]
    ) -> QuerySet[InventoryLevel]:
        return queryset.filter(pk__in=low_stock_level_ids()) if self.value() == "low" else queryset


@admin.register(InventoryLevel)
class InventoryLevelAdmin(LockedRecordsMixin, CSVAdminMixin, ModelAdmin):
    """Quantities change through adjustments, transfers and orders, which write the ledger.

    Damaged and quarantined units stay on hand but are not sold; staff mark them here.
    """

    editable_fields = ("stock_policy", "quantity_damaged", "quantity_quarantine")

    def has_import_csv_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        # The import records opening stock in the ledger, so it stays although adding is off.
        return ModelAdmin.has_add_permission(self, request) and self.has_change_permission(request)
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
    list_filter = (LowStockFilter, "warehouse", "stock_policy")
    search_fields = ("variant_id", "warehouse__code")

    template_columns = WMS_COLUMNS["inventory_levels"]
    template_sample_row = ["AVN-PLAP-001", "AVN-WH-001", "", "", "12", ""]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("inventory_levels", csv_text, actor=request.user)

    def save_model(
        self, request: HttpRequest, obj: InventoryLevel, form: Any, change: bool
    ) -> None:
        # Keep what a sale or cart changed since this page was loaded.
        current = InventoryLevel.objects.select_for_update().get(pk=obj.pk)
        for field in self.model._meta.concrete_fields:
            if field.name not in form.changed_data:
                setattr(obj, field.attname, getattr(current, field.attname))
        super().save_model(request, obj, form, change)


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

    template_columns = WMS_COLUMNS["inventory_batches"]
    template_sample_row = [
        "AVN-PLAP-001",
        "AVN-WH-001",
        "",
        "",
        "BATCH-001",
        "",
        "2026-01-01",
        "",
        "12",
        "",
        "",
        "true",
    ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("inventory_batches", csv_text, actor=request.user)


@admin.register(SerialNumber)
class SerialNumberAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("serial_number", "variant_id", "warehouse", "status", "created_at")
    list_filter = ("warehouse", "status")
    search_fields = ("serial_number", "variant_id")

    template_columns = WMS_COLUMNS["serial_numbers"]
    template_sample_row = ["AVN-PRT-001", "AVN-WH-001", "", "SN-0001", "", "", ""]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("serial_numbers", csv_text, actor=request.user)


@admin.register(InventoryMovement)
class InventoryMovementAdmin(_ViewOnlyAdmin):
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


@admin.register(InventoryReservation)
class InventoryReservationAdmin(_ViewOnlyAdmin):
    list_display = ("variant_id", "warehouse", "quantity", "status", "expires_at")
    list_filter = ("status", "warehouse")


@admin.register(InventoryAdjustment)
class InventoryAdjustmentAdmin(CSVAdminMixin, ModelAdmin):
    """The import takes a recount: real totals, saved here as approved differences."""

    actions_list = [
        "import_csv_action",
        "download_template_action",
        "download_xlsx_template_action",
    ]
    csv_columns = ["variant_sku", "counted_quantity", "warehouse_code", "count_ref"]
    csv_sample_row = ["AVN-PLAP-001", "12", "AVN-WH-001", "recount-1"]
    csv_filename_prefix = "stock_recount"
    list_display = (
        "variant_id",
        "warehouse",
        "adjustment_type",
        "quantity",
        "reason",
        "requested_by",
        "status",
        "created_at",
    )
    list_filter = ("status", "warehouse")
    actions = ["approve_selected_adjustments"]
    readonly_fields = ("status", "requested_by", "approved_by", "approved_at")

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("stock_recount", csv_text, actor=request.user)

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return _still(obj, InventoryAdjustment.STATUS_PENDING) and super().has_change_permission(
            request, obj
        )

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return _still(obj, InventoryAdjustment.STATUS_PENDING) and super().has_delete_permission(
            request, obj
        )

    def save_model(
        self, request: HttpRequest, obj: InventoryAdjustment, form: Any, change: bool
    ) -> None:
        if not change:
            obj.requested_by = request.user  # type: ignore[assignment]
        super().save_model(request, obj, form, change)

    @admin.action(description="Approve selected stock adjustments", permissions=["change"])
    def approve_selected_adjustments(
        self, request: HttpRequest, queryset: QuerySet[InventoryAdjustment]
    ) -> None:
        _run_each(
            request,
            queryset.filter(status=InventoryAdjustment.STATUS_PENDING),
            approve_adjustment,
            "Approved {} adjustment(s).",
        )


class InventoryTransferItemInline(TabularInline):
    model = InventoryTransferItem
    extra = 1
    readonly_fields = ("dispatched_quantity", "received_quantity", "damaged_quantity")


@admin.register(InventoryTransfer)
class InventoryTransferAdmin(ModelAdmin):
    """Stock moves when a transfer is dispatched and received, never by typing a status."""

    inlines = [InventoryTransferItemInline]
    actions = ["dispatch_selected", "receive_selected"]
    readonly_fields = ("status", "requested_by", "approved_by", "dispatched_at", "received_at")
    list_display = (
        "transfer_number",
        "source_warehouse",
        "destination_warehouse",
        "status",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("transfer_number",)

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return _still(obj, InventoryTransfer.STATUS_DRAFT) and super().has_change_permission(
            request, obj
        )

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return _still(obj, InventoryTransfer.STATUS_DRAFT) and super().has_delete_permission(
            request, obj
        )

    def save_model(
        self, request: HttpRequest, obj: InventoryTransfer, form: Any, change: bool
    ) -> None:
        if not change:
            obj.requested_by = request.user  # type: ignore[assignment]
        super().save_model(request, obj, form, change)

    @admin.action(description="Dispatch (takes stock from the source)", permissions=["change"])
    def dispatch_selected(
        self, request: HttpRequest, queryset: QuerySet[InventoryTransfer]
    ) -> None:
        _run_each(request, queryset, dispatch_transfer, "Dispatched {} transfer(s).")

    @admin.action(description="Receive (adds stock at the destination)", permissions=["change"])
    def receive_selected(
        self, request: HttpRequest, queryset: QuerySet[InventoryTransfer]
    ) -> None:
        _run_each(request, queryset, receive_transfer, "Received {} transfer(s).")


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

    template_columns = WMS_COLUMNS["reorder_rules"]
    template_sample_row = [
        "AVN-PLAP-001",
        "AVN-WH-001",
        "5",
        "50",
        "10",
        "20",
        "5",
        "7",
        "",
        "false",
        "true",
    ]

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

    template_columns = WMS_COLUMNS["supplier_products"]
    template_sample_row = [
        "SUP-001",
        "AVN-PLAP-001",
        "SUP-SKU-1",
        "500.00",
        "INR",
        "10",
        "7",
        "true",
        "true",
    ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_wms_csv_text("supplier_products", csv_text, actor=request.user)


class PurchaseOrderItemInline(TabularInline):
    model = PurchaseOrderItem
    extra = 1
    # Counted by *Receive goods*, which also raises the stock; typed here they would not.
    readonly_fields = ("received_quantity", "rejected_quantity")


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
    search_fields = ("purchase_order_number", "supplier__name", "supplier__code")
    actions = ["receive_goods_action"]

    @admin.action(
        description="Receive goods (adds the accepted units to stock)", permissions=["change"]
    )
    def receive_goods_action(
        self, request: HttpRequest, queryset: QuerySet[PurchaseOrder]
    ) -> HttpResponse | None:
        from catalog.services import get_variants_by_ids

        selected = request.POST.getlist(ACTION_CHECKBOX_NAME)
        po = self.get_queryset(request).filter(pk__in=selected).first()
        if len(selected) != 1 or po is None:
            messages.error(request, "Select a single supplier order to receive.")
            return None
        items = list(po.items.order_by("pk"))
        error = ""
        if request.POST.get("apply"):
            try:
                payload = [
                    {
                        "po_item_id": item.pk,
                        "accepted_quantity": int(request.POST.get(f"accepted_{item.pk}") or 0),
                        "rejected_quantity": int(request.POST.get(f"rejected_{item.pk}") or 0),
                    }
                    for item in items
                ]
                grn = receive_goods_against_po(
                    po=po,
                    items_payload=payload,
                    actor=request.user,
                    supplier_invoice_number=(request.POST.get("supplier_invoice") or "").strip(),
                )
            except ValueError:
                error = "Quantities must be whole numbers."
            except ValidationError as exc:
                error = "; ".join(exc.messages)
            else:
                po.refresh_from_db()
                messages.success(
                    request,
                    f"{po.purchase_order_number}: receipt {grn.receipt_number} saved, stock "
                    f"raised. The order is now {po.get_status_display().lower()}.",
                )
                return None
        variants = get_variants_by_ids([item.variant_id for item in items])
        rows = [
            {
                "item": item,
                "sku": variants.get(item.variant_id, {}).get("sku", f"variant {item.variant_id}"),
                "name": variants.get(item.variant_id, {}).get("product_name", ""),
                "open": max(item.ordered_quantity - item.received_quantity, 0),
                "accepted": request.POST.get(f"accepted_{item.pk}", ""),
                "rejected": request.POST.get(f"rejected_{item.pk}", ""),
            }
            for item in items
        ]
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "po": po,
            "rows": rows,
            "error": error,
            "supplier_invoice": request.POST.get("supplier_invoice", ""),
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "title": f"Receive goods for {po.purchase_order_number}",
        }
        return TemplateResponse(request, "admin/inventory/receive_goods.html", context)


class GoodsReceiptItemInline(TabularInline):
    model = GoodsReceiptItem
    extra = 0


@admin.register(GoodsReceipt)
class GoodsReceiptAdmin(_ViewOnlyAdmin):
    """Written by receive_goods_against_po(); a receipt typed here would not reach stock."""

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
    search_fields = (
        "receipt_number",
        "supplier_invoice_number",
        "purchase_order__purchase_order_number",
    )
