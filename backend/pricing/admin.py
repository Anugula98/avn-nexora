from __future__ import annotations

import json
from typing import Any

from django.contrib import admin
from django.http import HttpRequest
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import ActiveToggleMixin, CSVAdminMixin
from common.admin_ops import UnconnectedScreenMixin
from pricing.master_csv import import_pricing_csv_text
from pricing.master_services import update_price_list_item_with_history
from pricing.models import (
    CostPrice,
    Currency,
    CurrencyExchangeRate,
    CustomerPriceGroup,
    FinishRate,
    MaterialRate,
    PriceHistory,
    PriceList,
    PriceListItem,
    PricingConfigVersion,
    PricingRule,
    QuantityBreak,
    QuantityPriceTier,
)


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


@admin.register(Currency)
class CurrencyAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("code", "name", "symbol", "decimal_places", "is_default", "is_active")
    list_filter = ("is_default", "is_active")
    search_fields = ("code", "name")
    csv_columns = ["code", "name", "symbol", "decimal_places", "is_default", "is_active"]
    csv_sample_row = ["INR", "Indian Rupee", "₹", "2", "true", "true"]
    csv_filename_prefix = "currencies"

    def get_csv_row(self, obj: Currency) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.symbol,
            str(obj.decimal_places),
            str(obj.is_default).lower(),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_pricing_csv_text("currencies", csv_text, actor=request.user)


@admin.register(CustomerPriceGroup)
class CustomerPriceGroupAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("code", "name", "priority", "requires_approval", "is_active")
    list_filter = ("requires_approval", "is_active")
    search_fields = ("code", "name")
    csv_columns = ["code", "name", "description", "priority", "requires_approval", "is_active"]
    csv_sample_row = ["wholesale", "Wholesale", "Approved bulk buyers", "20", "true", "true"]
    csv_filename_prefix = "customer_price_groups"

    def get_csv_row(self, obj: CustomerPriceGroup) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.description,
            str(obj.priority),
            str(obj.requires_approval).lower(),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_pricing_csv_text("customer_price_groups", csv_text, actor=request.user)


@admin.register(PriceList)
class PriceListAdmin(UnconnectedScreenMixin, ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "code",
        "name",
        "currency",
        "customer_price_group",
        "priority",
        "price_includes_tax",
        "is_default",
        "is_active",
    )
    list_filter = (
        "currency",
        "customer_price_group",
        "price_includes_tax",
        "is_default",
        "is_active",
    )
    search_fields = ("code", "name")
    csv_columns = [
        "code",
        "name",
        "description",
        "currency_code",
        "customer_group_code",
        "priority",
        "price_includes_tax",
        "effective_from",
        "effective_to",
        "is_default",
        "is_active",
    ]
    csv_sample_row = [
        "retail-inr",
        "Default Retail INR",
        "Standard B2C retail prices",
        "INR",
        "retail",
        "100",
        "true",
        "2026-04-01",
        "",
        "true",
        "true",
    ]
    csv_filename_prefix = "price_lists"

    def get_csv_row(self, obj: PriceList) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.description,
            obj.currency.code,
            obj.customer_price_group.code if obj.customer_price_group else "",
            str(obj.priority),
            str(obj.price_includes_tax).lower(),
            str(obj.effective_from),
            str(obj.effective_to or ""),
            str(obj.is_default).lower(),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_pricing_csv_text("price_lists", csv_text, actor=request.user)


class QuantityPriceTierInline(TabularInline):
    model = QuantityPriceTier
    extra = 0


@admin.register(PriceListItem)
class PriceListItemAdmin(UnconnectedScreenMixin, ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    inlines = [QuantityPriceTierInline]
    list_display = (
        "price_list",
        "variant",
        "selling_price",
        "mrp",
        "minimum_selling_price",
        "effective_from",
        "is_active",
    )
    list_filter = ("price_list", "is_active")
    search_fields = ("variant__sku", "price_list__code")
    autocomplete_fields = ("variant", "price_list")
    csv_columns = [
        "price_list_code",
        "variant_sku",
        "selling_price",
        "mrp",
        "minimum_selling_price",
        "effective_from",
        "effective_to",
        "is_active",
    ]
    csv_sample_row = [
        "retail-inr",
        "AVN-PLAP-001",
        "599.00",
        "1299.00",
        "",
        "2026-04-01",
        "",
        "true",
    ]
    csv_filename_prefix = "price_list_items"

    def save_model(
        self, request: HttpRequest, obj: PriceListItem, form: Any, change: bool
    ) -> None:
        update_price_list_item_with_history(
            price_list=obj.price_list,
            variant=obj.variant,
            new_selling_price=obj.selling_price,
            new_mrp=obj.mrp,
            minimum_selling_price=obj.minimum_selling_price,
            effective_from=obj.effective_from,
            effective_to=obj.effective_to,
            reason="Admin price update",
            actor=request.user,
        )

    def get_csv_row(self, obj: PriceListItem) -> list[str]:
        return [
            obj.price_list.code,
            obj.variant.sku,
            str(obj.selling_price),
            str(obj.mrp) if obj.mrp is not None else "",
            str(obj.minimum_selling_price) if obj.minimum_selling_price is not None else "",
            str(obj.effective_from),
            str(obj.effective_to or ""),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_pricing_csv_text("price_list_items", csv_text, actor=request.user)


@admin.register(QuantityPriceTier)
class QuantityPriceTierAdmin(UnconnectedScreenMixin, ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "price_list_item",
        "minimum_quantity",
        "maximum_quantity",
        "pricing_method",
        "discount_percentage",
        "fixed_unit_price",
        "is_active",
    )
    list_filter = ("pricing_method", "is_active")
    search_fields = ("price_list_item__variant__sku", "price_list_item__price_list__code")
    csv_columns = [
        "price_list_code",
        "variant_sku",
        "minimum_quantity",
        "maximum_quantity",
        "pricing_method",
        "discount_percentage",
        "fixed_unit_price",
        "effective_from",
        "effective_to",
        "is_active",
    ]
    csv_sample_row = [
        "retail-inr",
        "AVN-PLAP-001",
        "5",
        "9",
        "discount_percentage",
        "5.00",
        "",
        "2026-04-01",
        "",
        "true",
    ]
    csv_filename_prefix = "quantity_price_tiers"

    def get_csv_row(self, obj: QuantityPriceTier) -> list[str]:
        return [
            obj.price_list_item.price_list.code,
            obj.price_list_item.variant.sku,
            str(obj.minimum_quantity),
            str(obj.maximum_quantity or ""),
            obj.pricing_method,
            str(obj.discount_percentage),
            str(obj.fixed_unit_price) if obj.fixed_unit_price is not None else "",
            str(obj.effective_from),
            str(obj.effective_to or ""),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_pricing_csv_text("quantity_price_tiers", csv_text, actor=request.user)


@admin.register(CostPrice)
class CostPriceAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "variant",
        "currency",
        "procurement_cost",
        "manufacturing_cost",
        "packaging_cost",
        "shipping_cost",
        "effective_from",
        "is_active",
    )
    list_filter = ("currency", "is_active")
    search_fields = ("variant__sku",)
    autocomplete_fields = ("variant",)
    csv_columns = [
        "variant_sku",
        "currency_code",
        "procurement_cost",
        "manufacturing_cost",
        "packaging_cost",
        "shipping_cost",
        "handling_cost",
        "other_cost",
        "effective_from",
        "effective_to",
        "is_active",
    ]
    csv_sample_row = [
        "AVN-PLAP-001",
        "INR",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "2026-04-01",
        "",
        "true",
    ]
    csv_filename_prefix = "cost_prices"

    def get_csv_row(self, obj: CostPrice) -> list[str]:
        return [
            obj.variant.sku,
            obj.currency.code,
            str(obj.procurement_cost),
            str(obj.manufacturing_cost),
            str(obj.packaging_cost),
            str(obj.shipping_cost),
            str(obj.handling_cost),
            str(obj.other_cost),
            str(obj.effective_from),
            str(obj.effective_to or ""),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_pricing_csv_text("cost_prices", csv_text, actor=request.user)


@admin.register(PriceHistory)
class PriceHistoryAdmin(ModelAdmin):
    list_display = (
        "variant",
        "price_list",
        "previous_price",
        "new_price",
        "change_reason",
        "changed_by",
        "changed_at",
    )
    list_filter = ("price_list",)
    search_fields = ("variant__sku", "change_reason")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(PricingRule)
class PricingRuleAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("code", "name", "priority", "is_stackable", "effective_from", "is_active")
    list_filter = ("is_stackable", "is_active")
    search_fields = ("code", "name", "description")
    csv_columns = [
        "code",
        "name",
        "description",
        "conditions",
        "actions",
        "priority",
        "is_stackable",
        "effective_from",
        "effective_to",
        "is_active",
    ]
    csv_sample_row = [
        "bulk-5-spool-5pct",
        "5+ Spools 5% Off",
        "5% off when ordering 5+ spools",
        '{"product_type": "filament", "min_quantity": 5}',
        '{"discount_percentage": "5.00"}',
        "50",
        "false",
        "2026-04-01",
        "",
        "true",
    ]
    csv_filename_prefix = "pricing_rules"

    def get_csv_row(self, obj: PricingRule) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.description,
            json.dumps(obj.conditions),
            json.dumps(obj.actions),
            str(obj.priority),
            str(obj.is_stackable).lower(),
            str(obj.effective_from),
            str(obj.effective_to or ""),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_pricing_csv_text("pricing_rules", csv_text, actor=request.user)


@admin.register(CurrencyExchangeRate)
class CurrencyExchangeRateAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "source_currency",
        "target_currency",
        "exchange_rate",
        "effective_from",
        "is_active",
    )
    list_filter = ("source_currency", "target_currency", "is_active")
    csv_columns = [
        "source_currency",
        "target_currency",
        "exchange_rate",
        "source_reference",
        "effective_from",
        "effective_to",
        "is_active",
    ]
    csv_sample_row = ["USD", "INR", "85.000000", "Placeholder rate", "2026-04-01", "", "false"]
    csv_filename_prefix = "currency_exchange_rates"

    def get_csv_row(self, obj: CurrencyExchangeRate) -> list[str]:
        return [
            obj.source_currency.code,
            obj.target_currency.code,
            str(obj.exchange_rate),
            obj.source_reference,
            str(obj.effective_from),
            str(obj.effective_to or ""),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_pricing_csv_text("currency_exchange_rates", csv_text, actor=request.user)
