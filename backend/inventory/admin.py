from django.contrib import admin
from unfold.admin import ModelAdmin

from inventory.models import (
    StockLevel,
    StockMovement,
    StockReservation,
    Supplier,
    Warehouse,
)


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
class StockLevelAdmin(ModelAdmin):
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
class StockMovementAdmin(ModelAdmin):
    list_display = ("variant_id", "warehouse", "movement_type", "quantity_delta", "reference_id")
    list_filter = ("movement_type", "warehouse")
    search_fields = ("reference_id", "reason")


@admin.register(StockReservation)
class StockReservationAdmin(ModelAdmin):
    list_display = ("variant_id", "warehouse", "owner_key", "quantity", "expires_at", "status")
    list_filter = ("status", "warehouse")
    search_fields = ("owner_key",)
