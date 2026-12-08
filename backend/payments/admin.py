from django.contrib import admin
from unfold.admin import ModelAdmin

from common.admin_mixins import CSVAdminMixin
from payments.models import Payment, PaymentEvent, ReconciliationMismatch, Refund


@admin.register(Payment)
class PaymentAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "order_id",
        "provider",
        "provider_order_id",
        "provider_payment_id",
        "amount_inr",
        "currency",
    )
    list_filter = ("provider", "currency")
    search_fields = ("provider_order_id", "provider_payment_id")


@admin.register(PaymentEvent)
class PaymentEventAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("idempotency_key", "event_type", "provider_order_id", "processed", "created_at")
    list_filter = ("event_type", "processed")
    search_fields = ("idempotency_key", "provider_order_id", "provider_payment_id")


@admin.register(Refund)
class RefundAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("payment", "provider_refund_id", "amount_inr", "status")
    list_filter = ("status",)
    search_fields = ("provider_refund_id", "idempotency_key")


@admin.register(ReconciliationMismatch)
class ReconciliationMismatchAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("payment", "local_status", "provider_status", "resolved")
    list_filter = ("resolved", "local_status", "provider_status")
