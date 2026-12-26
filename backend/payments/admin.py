from django.contrib import admin
from unfold.admin import ModelAdmin

from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, StaffRBACMixin
from payments.models import Payment, PaymentEvent, ReconciliationMismatch, Refund


@admin.register(Payment)
class PaymentAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_finance",)
    list_display = (
        "order_id",
        "provider",
        "provider_order_id",
        "provider_payment_id",
        "raw_response_ref",
        "amount_inr",
        "currency",
        "status",
    )
    list_filter = ("status", "provider", "currency")
    search_fields = (
        "order__order_number",
        "order__customer_email",
        "provider_order_id",
        "provider_payment_id",
        "raw_response_ref",
    )


@admin.register(PaymentEvent)
class PaymentEventAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_finance",)
    list_display = ("idempotency_key", "event_type", "provider_order_id", "processed", "created_at")
    list_filter = ("event_type", "processed")
    search_fields = ("idempotency_key", "provider_order_id", "provider_payment_id")


@admin.register(Refund)
class RefundAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_finance",)
    list_display = ("payment", "return_request", "provider_refund_id", "amount_inr", "status")
    list_filter = ("status",)
    search_fields = ("provider_refund_id", "idempotency_key", "payment__order__order_number")


@admin.register(ReconciliationMismatch)
class ReconciliationMismatchAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_finance",)
    editable_fields = ("resolved",)
    list_display = (
        "payment",
        "local_status",
        "provider_status",
        "local_amount_paise",
        "provider_amount_paise",
        "resolved",
    )
    list_filter = ("resolved", "local_status", "provider_status")
    search_fields = ("payment__order__order_number", "payment__provider_payment_id")
