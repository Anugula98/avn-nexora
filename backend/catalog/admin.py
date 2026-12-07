from django import forms
from django.contrib import admin
from django.utils.html import format_html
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
from common.media_service import MediaService, MediaServiceError


def _render_thumbnail(url: str, alt: str) -> str:
    if not url:
        return "—"
    return format_html(
        '<img src="{}" alt="{}" '
        'style="height:36px;width:36px;object-fit:cover;border-radius:6px;" />',
        url,
        alt,
    )


def _upload_image_to_cloudinary(image_file: object, folder: str) -> tuple[str, str, str]:
    """Upload a Django UploadedFile to Cloudinary and return (image_url, thumb_url, medium_url)."""
    if not MediaService.is_configured():
        raise forms.ValidationError(
            "Cloudinary is not configured. Set CLOUDINARY_URL or CLOUDINARY_* env vars first."
        )
    try:
        uploaded = MediaService.upload_image(image_file, folder=folder)
        thumb = MediaService.generate_responsive_url(uploaded.public_id, width=300)
        medium = MediaService.generate_responsive_url(uploaded.public_id, width=800)
        return uploaded.secure_url, thumb, medium
    except MediaServiceError as exc:
        raise forms.ValidationError(f"Cloudinary upload failed: {exc}") from exc


class ProductAdminForm(forms.ModelForm):
    upload_image = forms.ImageField(
        required=False,
        label="Upload Image to Cloudinary",
        help_text="Optional: upload an image file directly to Cloudinary to auto-fill Image URL.",
    )

    class Meta:
        model = Product
        fields = "__all__"

    def clean(self) -> dict[str, object]:
        cleaned = super().clean() or {}
        image_file = cleaned.get("upload_image")
        if image_file:
            secure_url, _, _ = _upload_image_to_cloudinary(image_file, folder="avn-nexora/products")
            cleaned["image_url"] = secure_url
        return cleaned


class ProductMediaAdminForm(forms.ModelForm):
    upload_image = forms.ImageField(
        required=False,
        label="Upload Image to Cloudinary",
        help_text="Optional: upload an image file directly to Cloudinary to auto-fill URLs.",
    )

    class Meta:
        model = ProductMedia
        fields = "__all__"

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)  # type: ignore[arg-type]
        self.fields["image_url"].required = False

    def clean(self) -> dict[str, object]:
        cleaned = super().clean() or {}
        image_file = cleaned.get("upload_image")
        if image_file:
            secure_url, thumb, medium = _upload_image_to_cloudinary(
                image_file, folder="avn-nexora/products"
            )
            cleaned["image_url"] = secure_url
            if not cleaned.get("thumb_url"):
                cleaned["thumb_url"] = thumb
            if not cleaned.get("medium_url"):
                cleaned["medium_url"] = medium
        elif not cleaned.get("image_url"):
            self.add_error("image_url", "Provide an Image URL or upload an image to Cloudinary.")
        return cleaned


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
    form = ProductAdminForm
    list_display = (
        "image_preview",
        "name",
        "product_type",
        "brand",
        "category",
        "is_featured",
        "is_active",
        "created_at",
    )
    list_filter = (
        "product_type",
        "is_featured",
        "is_active",
        "is_bundle",
        "is_demo",
        "brand",
        "category",
    )
    search_fields = ("name", "slug", "short_description")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [ProductVariantInline, ProductMediaInline, AttributeValueInline]
    fieldsets = (
        (
            "Basic Information",
            {
                "fields": (
                    "name",
                    "slug",
                    "product_type",
                    "brand",
                    "category",
                    "short_description",
                    "description",
                )
            },
        ),
        (
            "Media & Resources",
            {
                "fields": ("upload_image", "image_url", "datasheet_url", "video_url", "highlights"),
            },
        ),
        (
            "Shipping, Warranty & MOQ",
            {
                "fields": (
                    "warranty_months",
                    "lead_time_days",
                    "min_order_quantity",
                    "weight_grams",
                    "dimensions_cm",
                ),
            },
        ),
        (
            "Visibility & Bundles",
            {
                "fields": (
                    "is_active",
                    "is_featured",
                    "is_bundle",
                    "bundle_discount_percent",
                    "is_demo",
                ),
            },
        ),
        (
            "SEO",
            {
                "classes": ("collapse",),
                "fields": ("meta_title", "meta_description"),
            },
        ),
    )

    @admin.display(description="Image")
    def image_preview(self, obj: Product) -> str:
        url = obj.image_url or next((m.thumb_url or m.image_url for m in obj.media.all()), "")
        return _render_thumbnail(url, obj.name)


@admin.register(ProductVariant)
class ProductVariantAdmin(ModelAdmin):
    list_display = (
        "sku",
        "product",
        "title",
        "price_inr",
        "mrp_inr",
        "gst_rate",
        "hsn_code",
        "is_active",
    )
    list_filter = ("is_active", "gst_rate", "material", "colour")
    search_fields = ("sku", "title", "product__name")


@admin.register(ProductMedia)
class ProductMediaAdmin(ModelAdmin):
    form = ProductMediaAdminForm
    list_display = ("image_preview", "product", "variant", "is_primary", "sort_order", "image_url")
    list_filter = ("is_primary",)
    search_fields = ("product__name", "alt_text", "image_url")
    fields = (
        "product",
        "variant",
        "upload_image",
        "image_url",
        "thumb_url",
        "medium_url",
        "alt_text",
        "sort_order",
        "is_primary",
    )

    @admin.display(description="Preview")
    def image_preview(self, obj: ProductMedia) -> str:
        return _render_thumbnail(obj.thumb_url or obj.image_url, obj.alt_text or obj.product.name)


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
