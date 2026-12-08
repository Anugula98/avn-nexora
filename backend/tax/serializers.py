from __future__ import annotations

from rest_framework import serializers

from tax.models import (
    HSNCode,
    ProductTaxMapping,
    SACCode,
    TaxCategory,
    TaxJurisdiction,
    TaxRate,
    TaxRule,
    VariantTaxMapping,
)


class TaxCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxCategory
        fields = [
            "id",
            "code",
            "name",
            "description",
            "tax_treatment",
            "is_active",
            "created_at",
            "updated_at",
        ]


class TaxRateSerializer(serializers.ModelSerializer):
    tax_category_code = serializers.CharField(source="tax_category.code", read_only=True)

    class Meta:
        model = TaxRate
        fields = [
            "id",
            "code",
            "name",
            "tax_category",
            "tax_category_code",
            "gst_rate",
            "cgst_rate",
            "sgst_rate",
            "utgst_rate",
            "igst_rate",
            "cess_rate",
            "effective_from",
            "effective_to",
            "notification_reference",
            "source_url",
            "verification_status",
            "is_active",
            "created_at",
            "updated_at",
        ]


class HSNCodeSerializer(serializers.ModelSerializer):
    tax_category_code = serializers.CharField(source="tax_category.code", read_only=True)

    class Meta:
        model = HSNCode
        fields = [
            "id",
            "code",
            "description",
            "tax_category",
            "tax_category_code",
            "effective_from",
            "effective_to",
            "source_reference",
            "verification_status",
            "is_active",
            "created_at",
            "updated_at",
        ]


class SACCodeSerializer(serializers.ModelSerializer):
    tax_category_code = serializers.CharField(source="tax_category.code", read_only=True)

    class Meta:
        model = SACCode
        fields = [
            "id",
            "code",
            "description",
            "tax_category",
            "tax_category_code",
            "effective_from",
            "effective_to",
            "source_reference",
            "verification_status",
            "is_active",
            "created_at",
            "updated_at",
        ]


class ProductTaxMappingSerializer(serializers.ModelSerializer):
    product_slug = serializers.CharField(source="product.slug", read_only=True)
    hsn = serializers.CharField(source="hsn_code.code", read_only=True, default="")
    sac = serializers.CharField(source="sac_code.code", read_only=True, default="")

    class Meta:
        model = ProductTaxMapping
        fields = [
            "id",
            "product",
            "product_slug",
            "hsn_code",
            "hsn",
            "sac_code",
            "sac",
            "tax_category",
            "price_includes_tax",
            "effective_from",
            "effective_to",
            "verification_status",
            "is_active",
            "created_at",
            "updated_at",
        ]


class VariantTaxMappingSerializer(serializers.ModelSerializer):
    variant_sku = serializers.CharField(source="variant.sku", read_only=True)
    hsn = serializers.CharField(source="hsn_code.code", read_only=True, default="")
    sac = serializers.CharField(source="sac_code.code", read_only=True, default="")

    class Meta:
        model = VariantTaxMapping
        fields = [
            "id",
            "variant",
            "variant_sku",
            "hsn_code",
            "hsn",
            "sac_code",
            "sac",
            "tax_category",
            "price_includes_tax",
            "effective_from",
            "effective_to",
            "verification_status",
            "is_active",
            "created_at",
            "updated_at",
        ]


class TaxJurisdictionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxJurisdiction
        fields = [
            "id",
            "country_code",
            "state_code",
            "state_name",
            "jurisdiction_type",
            "is_active",
        ]


class TaxRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxRule
        fields = [
            "id",
            "code",
            "name",
            "description",
            "priority",
            "conditions",
            "tax_treatment",
            "effective_from",
            "effective_to",
            "is_active",
            "created_at",
            "updated_at",
        ]
