from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from catalog.models import (
    AttributeDefinition,
    AttributeValue,
    Brand,
    BundleItem,
    Category,
    Product,
    ProductCompatibility,
    ProductMedia,
    ProductVariant,
)


class ProductVariantInline(TabularInline):
    model = ProductVariant
    extra = 1


class ProductMediaInline(TabularInline):
    model = ProductMedia
    extra = 1


class AttributeValueInline(TabularInline):
    model = AttributeValue
    extra = 1


@admin.register(Brand)
class BrandAdmin(ModelAdmin):
    list_display = ("name", "slug", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ("name", "slug", "parent", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display = (
        "name",
        "slug",
        "product_type",
        "brand",
        "category",
        "is_active",
        "is_bundle",
        "is_demo",
        "created_at",
    )
    list_filter = ("product_type", "is_active", "is_bundle", "is_demo", "brand", "category")
    search_fields = ("name", "slug", "short_description")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [ProductVariantInline, ProductMediaInline, AttributeValueInline]


@admin.register(ProductVariant)
class ProductVariantAdmin(ModelAdmin):
    list_display = ("sku", "product", "title", "price_inr", "gst_rate", "hsn_code", "is_active")
    list_filter = ("is_active", "gst_rate", "material", "colour")
    search_fields = ("sku", "title", "product__name")


@admin.register(ProductMedia)
class ProductMediaAdmin(ModelAdmin):
    list_display = ("product", "variant", "is_primary", "sort_order", "image_url")
    list_filter = ("is_primary",)
    search_fields = ("product__name", "alt_text", "image_url")


@admin.register(AttributeDefinition)
class AttributeDefinitionAdmin(ModelAdmin):
    list_display = ("product_type", "name", "code", "unit", "sort_order")
    list_filter = ("product_type",)
    search_fields = ("name", "code")


@admin.register(AttributeValue)
class AttributeValueAdmin(ModelAdmin):
    list_display = ("product", "definition", "value")
    search_fields = ("product__name", "definition__name", "value")


@admin.register(ProductCompatibility)
class ProductCompatibilityAdmin(ModelAdmin):
    list_display = ("source_product", "target_product", "notes")
    search_fields = ("source_product__name", "target_product__name")


@admin.register(BundleItem)
class BundleItemAdmin(ModelAdmin):
    list_display = ("bundle_product", "variant", "quantity")
    search_fields = ("bundle_product__name", "variant__sku")
