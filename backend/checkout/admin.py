from typing import Any

from django.contrib import admin
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from checkout.models import CheckoutSession, Seller
from checkout.sellers import AUDITED_FIELDS, save_seller
from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, StaffRBACMixin


@admin.register(Seller)
class SellerAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    """Edit the legal seller. Adding, deleting and importing stay off: one seller for now."""

    view_permissions = ("accounts.manage_finance",)
    editable_fields = AUDITED_FIELDS
    list_display = ("legal_name", "gstin", "state_name", "state_code", "is_default")
    search_fields = ("legal_name", "gstin")

    def save_model(self, request: HttpRequest, obj: Seller, form: Any, change: bool) -> None:
        save_seller(obj, actor=request.user)  # audits the change without the bank details


@admin.register(CheckoutSession)
class CheckoutSessionAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("session_token", "cart_id", "user_id", "customer_email", "pin_code")
    search_fields = ("session_token", "customer_email", "pin_code")
