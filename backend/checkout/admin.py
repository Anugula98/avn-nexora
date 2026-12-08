from django.contrib import admin
from unfold.admin import ModelAdmin

from checkout.models import CheckoutSession, SellerSettings
from common.admin_mixins import CSVAdminMixin


@admin.register(SellerSettings)
class SellerSettingsAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("legal_name", "gstin", "state_name", "state_code")
    search_fields = ("legal_name", "gstin")


@admin.register(CheckoutSession)
class CheckoutSessionAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("session_token", "cart_id", "user_id", "customer_email", "pin_code")
    search_fields = ("session_token", "customer_email", "pin_code")
