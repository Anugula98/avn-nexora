from django.contrib import admin
from unfold.admin import ModelAdmin

from checkout.models import CheckoutSession, SellerSettings


@admin.register(SellerSettings)
class SellerSettingsAdmin(ModelAdmin):
    list_display = ("legal_name", "gstin", "state_name", "state_code")
    search_fields = ("legal_name", "gstin")


@admin.register(CheckoutSession)
class CheckoutSessionAdmin(ModelAdmin):
    list_display = ("session_token", "cart_id", "user_id", "customer_email", "pin_code")
    search_fields = ("session_token", "customer_email", "pin_code")
