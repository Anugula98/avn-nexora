from __future__ import annotations

from typing import Any

from rest_framework import serializers

from catalog.models import (
    AttributeValue,
    Brand,
    Category,
    Product,
    ProductCompatibility,
    ProductMedia,
    ProductVariant,
)


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "slug", "logo_url", "description", "is_active"]


class CategorySerializer(serializers.ModelSerializer):
    parent_slug = serializers.CharField(source="parent.slug", read_only=True, default="")

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "slug",
            "image_url",
            "parent",
            "parent_slug",
            "description",
            "meta_title",
            "meta_description",
            "is_active",
        ]


class ProductVariantSerializer(serializers.ModelSerializer):
    stock_status = serializers.SerializerMethodField()
    low_stock_count = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "sku",
            "title",
            "price_inr",
            "mrp_inr",
            "gst_rate",
            "hsn_code",
            "colour",
            "colour_hex",
            "material",
            "is_active",
            "stock_status",
            "low_stock_count",
        ]

    def get_stock_status(self, obj: ProductVariant) -> str:
        stock_map: dict[int, dict[str, Any]] = self.context.get("stock_map", {})
        info = stock_map.get(obj.pk)
        if not info:
            return "out_of_stock"
        return str(info.get("status", "out_of_stock"))

    def get_low_stock_count(self, obj: ProductVariant) -> int | None:
        stock_map: dict[int, dict[str, Any]] = self.context.get("stock_map", {})
        info = stock_map.get(obj.pk)
        if not info:
            return None
        val = info.get("low_stock_count")
        return int(val) if val is not None else None


class ProductMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductMedia
        fields = [
            "id",
            "variant_id",
            "image_url",
            "thumb_url",
            "medium_url",
            "alt_text",
            "is_primary",
        ]


class AttributeValueSerializer(serializers.ModelSerializer):
    code = serializers.CharField(source="definition.code", read_only=True)
    name = serializers.CharField(source="definition.name", read_only=True)
    unit = serializers.CharField(source="definition.unit", read_only=True)

    class Meta:
        model = AttributeValue
        fields = ["code", "name", "unit", "value"]


class CompatibilitySerializer(serializers.ModelSerializer):
    target_id = serializers.IntegerField(source="target_product.id", read_only=True)
    target_name = serializers.CharField(source="target_product.name", read_only=True)
    target_slug = serializers.CharField(source="target_product.slug", read_only=True)

    class Meta:
        model = ProductCompatibility
        fields = ["target_id", "target_name", "target_slug", "notes"]


class ProductListSerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source="brand.name", read_only=True)
    brand_slug = serializers.CharField(source="brand.slug", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    media = ProductMediaSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "product_type",
            "brand_name",
            "brand_slug",
            "category_name",
            "category_slug",
            "short_description",
            "image_url",
            "is_featured",
            "warranty_months",
            "lead_time_days",
            "min_order_quantity",
            "is_demo",
            "is_bundle",
            "bundle_discount_percent",
            "variants",
            "media",
        ]


class ProductDetailSerializer(ProductListSerializer):
    attributes = AttributeValueSerializer(many=True, read_only=True)
    compatible_with = CompatibilitySerializer(many=True, read_only=True)

    class Meta(ProductListSerializer.Meta):
        fields = [
            *ProductListSerializer.Meta.fields,
            "description",
            "datasheet_url",
            "video_url",
            "highlights",
            "weight_grams",
            "dimensions_cm",
            "meta_title",
            "meta_description",
            "attributes",
            "compatible_with",
        ]


class AdminProductWriteSerializer(serializers.ModelSerializer):
    attributes = serializers.ListField(
        child=serializers.DictField(), required=False, write_only=True
    )

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "product_type",
            "brand",
            "category",
            "short_description",
            "description",
            "image_url",
            "datasheet_url",
            "video_url",
            "highlights",
            "warranty_months",
            "lead_time_days",
            "min_order_quantity",
            "weight_grams",
            "dimensions_cm",
            "is_featured",
            "is_active",
            "is_bundle",
            "bundle_discount_percent",
            "meta_title",
            "meta_description",
            "attributes",
        ]


class AdminVariantWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "sku",
            "title",
            "price_inr",
            "mrp_inr",
            "gst_rate",
            "hsn_code",
            "colour",
            "colour_hex",
            "material",
            "is_active",
        ]
