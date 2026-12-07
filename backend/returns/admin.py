from django.contrib import admin
from unfold.admin import ModelAdmin

from returns.models import (
    ReturnPolicySettings,
    ReturnRequest,
    WarrantyClaim,
    WarrantyRegistration,
)


@admin.register(ReturnPolicySettings)
class ReturnPolicySettingsAdmin(ModelAdmin):
    list_display = ("return_window_days", "requires_legal_review", "updated_at")


@admin.register(ReturnRequest)
class ReturnRequestAdmin(ModelAdmin):
    list_display = ("order_id", "customer_email", "reason")
    search_fields = ("customer_email", "reason")


@admin.register(WarrantyRegistration)
class WarrantyRegistrationAdmin(ModelAdmin):
    list_display = ("serial_number", "customer_email", "order_id", "variant_id", "warranty_months")
    search_fields = ("serial_number", "customer_email")


@admin.register(WarrantyClaim)
class WarrantyClaimAdmin(ModelAdmin):
    list_display = ("registration", "status", "support_ticket_id", "created_at")
    list_filter = ("status",)
