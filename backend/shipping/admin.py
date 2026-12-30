from typing import Any

from django.contrib import admin
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from unfold.admin import ModelAdmin

from common.admin_mixins import ActiveToggleMixin, CSVAdminMixin
from common.admin_ops import LockedRecordsMixin
from shipping.models import (
    DeliveryArea,
    DeliverySettings,
    Shipment,
    ShipmentItem,
    ShippingRate,
    TrackingEvent,
)


@admin.register(Shipment)
class ShipmentAdmin(LockedRecordsMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("order_id", "awb_number", "courier", "status", "warehouse_id", "weight_grams")
    list_filter = ("status", "courier")
    search_fields = ("awb_number", "order__order_number", "order__customer_email")


@admin.register(ShipmentItem)
class ShipmentItemAdmin(LockedRecordsMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("shipment", "order_line_id", "quantity")


@admin.register(TrackingEvent)
class TrackingEventAdmin(LockedRecordsMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("shipment", "event_key", "courier_status", "mapped_order_status", "location")
    list_filter = ("mapped_order_status",)
    search_fields = ("event_key", "courier_status", "location")


@admin.register(ShippingRate)
class ShippingRateAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("pin_prefix", "carrier", "flat_rate_inr", "estimated_days", "is_active")
    list_filter = ("is_active", "carrier")
    search_fields = ("pin_prefix", "carrier")


@admin.register(DeliveryArea)
class DeliveryAreaAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("pin_prefix", "name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("pin_prefix", "name")


@admin.register(DeliverySettings)
class DeliverySettingsAdmin(ModelAdmin):
    """One record: staff add it once and change it from then on."""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return super().has_add_permission(request) and not DeliverySettings.objects.exists()

    def changelist_view(self, request: HttpRequest, extra_context: Any = None) -> HttpResponse:
        if not self.has_view_permission(request):
            return super().changelist_view(request, extra_context)  # refuses
        first = DeliverySettings.objects.first()
        if first is None:
            return redirect("admin:shipping_deliverysettings_add")
        return redirect("admin:shipping_deliverysettings_change", first.pk)
