from django.contrib import admin

from pricing.models import FinishRate, MaterialRate, PricingConfigVersion, QuantityBreak


class MaterialRateInline(admin.TabularInline):
    model = MaterialRate
    extra = 0


class FinishRateInline(admin.TabularInline):
    model = FinishRate
    extra = 0


class QuantityBreakInline(admin.TabularInline):
    model = QuantityBreak
    extra = 0


@admin.register(PricingConfigVersion)
class PricingConfigVersionAdmin(admin.ModelAdmin):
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
