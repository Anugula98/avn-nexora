from django.contrib import admin

from quotations.models import QuotationSettings, QuoteRequest, QuoteStatusHistory


class QuoteStatusHistoryInline(admin.TabularInline):
    model = QuoteStatusHistory
    extra = 0
    readonly_fields = ("from_status", "to_status", "actor_email", "reason", "created_at")


@admin.register(QuotationSettings)
class QuotationSettingsAdmin(admin.ModelAdmin):
    list_display = ("default_expiry_hours", "review_sla_hours", "updated_at")


@admin.register(QuoteRequest)
class QuoteRequestAdmin(admin.ModelAdmin):
    list_display = (
        "quote_number",
        "customer_email",
        "status",
        "final_total_inr",
        "expires_at",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("quote_number", "customer_email")
    inlines = [QuoteStatusHistoryInline]
