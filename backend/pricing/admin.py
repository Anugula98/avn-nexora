from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from pricing.models import FinishRate, MaterialRate, PricingConfigVersion, QuantityBreak


class MaterialRateInline(TabularInline):
    model = MaterialRate
    extra = 0


class FinishRateInline(TabularInline):
    model = FinishRate
    extra = 0


class QuantityBreakInline(TabularInline):
    model = QuantityBreak
    extra = 0


@admin.register(PricingConfigVersion)
class PricingConfigVersionAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "version",
        "is_active",
        "machine_rate_per_hour_inr",
        "markup_percent",
        "minimum_charge_inr",
        "created_at",
    )
    list_filter = ("is_active",)
    inlines = [MaterialRateInline, FinishRateInline, QuantityBreakInline]
