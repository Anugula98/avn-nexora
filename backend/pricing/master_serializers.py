from __future__ import annotations

from rest_framework import serializers

from pricing.models import (
    CostPrice,
    Currency,
    CurrencyExchangeRate,
    CustomerPriceGroup,
    PriceHistory,
    PriceList,
    PriceListItem,
    PricingRule,
    QuantityPriceTier,
)


class CurrencySerializer(serializers.ModelSerializer):
    class Meta:
        model = Currency
        fields = [
            "id",
            "code",
            "name",
            "symbol",
            "decimal_places",
            "is_default",
            "is_active",
            "created_at",
            "updated_at",
        ]


class CustomerPriceGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerPriceGroup
        fields = [
            "id",
            "code",
            "name",
            "description",
            "priority",
            "requires_approval",
            "is_active",
            "created_at",
            "updated_at",
        ]


class PriceListSerializer(serializers.ModelSerializer):
    currency_code = serializers.CharField(source="currency.code", read_only=True)
    customer_group_code = serializers.CharField(
        source="customer_price_group.code", read_only=True, default=""
    )

    class Meta:
        model = PriceList
        fields = [
            "id",
            "code",
            "name",
            "description",
            "currency",
            "currency_code",
            "customer_price_group",
            "customer_group_code",
            "priority",
            "price_includes_tax",
            "effective_from",
            "effective_to",
            "is_default",
            "is_active",
            "created_at",
            "updated_at",
        ]


class PriceListItemSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="variant.sku", read_only=True)
    price_list_code = serializers.CharField(source="price_list.code", read_only=True)

    class Meta:
        model = PriceListItem
        fields = [
            "id",
            "price_list",
            "price_list_code",
            "variant",
            "sku",
            "selling_price",
            "mrp",
            "minimum_selling_price",
            "effective_from",
            "effective_to",
            "is_active",
            "created_at",
            "updated_at",
        ]


class QuantityPriceTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuantityPriceTier
        fields = [
            "id",
            "price_list_item",
            "minimum_quantity",
            "maximum_quantity",
            "pricing_method",
            "discount_percentage",
            "fixed_unit_price",
            "effective_from",
            "effective_to",
            "is_active",
        ]


class CostPriceSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="variant.sku", read_only=True)
    total_cost = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = CostPrice
        fields = [
            "id",
            "variant",
            "sku",
            "currency",
            "procurement_cost",
            "manufacturing_cost",
            "packaging_cost",
            "shipping_cost",
            "handling_cost",
            "other_cost",
            "total_cost",
            "effective_from",
            "effective_to",
            "is_active",
            "created_at",
            "updated_at",
        ]


class PriceHistorySerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="variant.sku", read_only=True)
    price_list_code = serializers.CharField(source="price_list.code", read_only=True)

    class Meta:
        model = PriceHistory
        fields = [
            "id",
            "variant",
            "sku",
            "price_list",
            "price_list_code",
            "previous_price",
            "new_price",
            "previous_mrp",
            "new_mrp",
            "change_reason",
            "changed_by",
            "changed_at",
        ]


class PricingRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = PricingRule
        fields = [
            "id",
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
            "created_at",
            "updated_at",
        ]


class CurrencyExchangeRateSerializer(serializers.ModelSerializer):
    source_code = serializers.CharField(source="source_currency.code", read_only=True)
    target_code = serializers.CharField(source="target_currency.code", read_only=True)

    class Meta:
        model = CurrencyExchangeRate
        fields = [
            "id",
            "source_currency",
            "source_code",
            "target_currency",
            "target_code",
            "exchange_rate",
            "source_reference",
            "effective_from",
            "effective_to",
            "is_active",
        ]
