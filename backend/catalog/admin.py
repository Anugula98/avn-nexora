from __future__ import annotations

import csv
import io
import json
from decimal import Decimal, InvalidOperation
from typing import Any

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import OuterRef, Q, QuerySet, Subquery
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.text import slugify
from taggit.admin import TagAdmin
from taggit.models import Tag
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import action

from audit.services import record_audit_event
from catalog.attribute_csv import import_attribute_csv_text
from catalog.attribute_services import validate_attribute_value
from catalog.compatibility_csv import import_compatibility_csv_text
from catalog.compatibility_services import (
    validate_rule_conditions,
    verify_product_compatibility,
    verify_variant_compatibility,
)
from catalog.models import (
    AttributeDefinition,
    AttributeGroup,
    AttributeOption,
    AttributeValue,
    Brand,
    BundleItem,
    Category,
    CompatibilityRule,
    CompatibilityType,
    Model3D,
    Product,
    ProductCompatibility,
    ProductFitNote,
    ProductKeyFact,
    ProductTypeAttribute,
    ProductVariant,
    StockAlert,
    VariantAttributeValue,
    VariantCompatibility,
    VariantPrice,
    VerificationStatusChoices,
)
from catalog.services import (
    PRODUCT_MAKER_COLUMN,
    PRODUCT_ORDER_COLUMNS,
    PRODUCT_ORIGIN_COLUMNS,
    PRODUCT_TEXT_COLUMNS,
    VARIANT_SHIPPING_COLUMNS,
    export_products_csv,
    import_products_csv,
    product_order_cells,
    variant_shipping_cells,
    variants_for_sale_without_stock,
)
from checkout.models import Seller
from checkout.sellers import legal_name_warnings
from common.admin_mixins import ActiveToggleMixin, CSVAdminMixin
from common.media_service import MediaService, MediaServiceError
from inventory.services import (
    get_in_stock_variant_ids,
    get_stock_status_map,
    list_active_warehouses,
    request_stock_change,
)
from media_master.admin_forms import MediaLinkInline, ProductMediaLinkInline
from media_master.models import MediaLink


def _render_thumbnail(url: str, alt: str, size: int = 36) -> str:
    if not url:
        return "—"
    return format_html(
        '<img src="{}" alt="{}" '
        'style="height:{}px;width:{}px;object-fit:cover;'
        'border-radius:6px;border:1px solid #e5e7eb;" />',
        url,
        alt,
        size,
        size,
    )


def _render_stock_badge(available: int) -> str:
    if available <= 0:
        bg, fg, label = "#fee2e2", "#b91c1c", "0 out of stock"
    elif available <= 5:
        bg, fg, label = "#fef3c7", "#b45309", f"{available} low"
    else:
        bg, fg, label = "#dcfce7", "#15803d", f"{available} in stock"
    return format_html(
        '<span style="display:inline-block;padding:2px 8px;border-radius:9999px;'
        'font-size:11px;font-weight:600;background:{};color:{};">{}</span>',
        bg,
        fg,
        label,
    )


def _upload_to_cloudinary(
    file_obj: Any, folder: str, resource_type: str = "image"
) -> tuple[str, str, str]:
    """Upload an image or raw PDF file to Cloudinary and return (url, thumb_url, medium_url)."""
    if not MediaService.is_configured():
        raise forms.ValidationError(
            "Cloudinary is not configured. Set CLOUDINARY_URL or CLOUDINARY_* env vars first."
        )
    try:
        uploaded = MediaService.upload_image(file_obj, folder=folder, resource_type=resource_type)
        if resource_type == "image":
            thumb = MediaService.generate_responsive_url(uploaded.public_id, width=300)
            medium = MediaService.generate_responsive_url(uploaded.public_id, width=800)
            return uploaded.secure_url, thumb, medium
        return uploaded.secure_url, "", ""
    except MediaServiceError as exc:
        raise forms.ValidationError(f"Cloudinary upload failed: {exc}") from exc


class BrandAdminForm(forms.ModelForm):
    upload_image = forms.ImageField(
        required=False,
        label="Upload Logo to Cloudinary",
        help_text="Optional: upload brand logo to Cloudinary to auto-fill Logo URL.",
    )

    class Meta:
        model = Brand
        fields = "__all__"

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean() or {}
        image_file = cleaned.get("upload_image")
        if image_file:
            secure_url, _, _ = _upload_to_cloudinary(image_file, folder="brands")
            cleaned["logo_url"] = secure_url
        return cleaned


class CategoryAdminForm(forms.ModelForm):
    upload_image = forms.ImageField(
        required=False,
        label="Upload Image to Cloudinary",
        help_text="Optional: upload category image to Cloudinary to auto-fill Image URL.",
    )
    upload_menu_image = forms.ImageField(
        required=False,
        label="Upload menu picture",
        help_text="Optional: fills in the menu picture URL. Best 440 x 396, transparent.",
    )
    upload_menu_turntable = forms.ImageField(
        required=False,
        label="Upload menu turntable",
        help_text="Optional: fills in the menu turntable URL. 4840 x 396: 11 angles side by side.",
    )

    class Meta:
        model = Category
        fields = "__all__"

    def clean_upload_menu_turntable(self) -> Any:
        strip = self.cleaned_data.get("upload_menu_turntable")
        # Each angle is 440 x 396. Another shape would show parts of two angles at once.
        if strip and abs(strip.image.width / strip.image.height / (11 * 440 / 396) - 1) > 0.02:
            raise forms.ValidationError(
                "The turntable must be 11 angles side by side, 4840 x 396 pixels."
            )
        return strip

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean() or {}
        if (cleaned.get("menu_turntable_url") or cleaned.get("upload_menu_turntable")) and not (
            cleaned.get("menu_image_url") or cleaned.get("upload_menu_image")
        ):
            # Phones, and visitors who turned motion off, see only the still picture.
            self.add_error("menu_image_url", "Add the still menu picture too.")
        if self.errors:
            return cleaned  # nothing is uploaded for a form that is not saved
        for upload, field in (
            ("upload_menu_image", "menu_image_url"),
            ("upload_menu_turntable", "menu_turntable_url"),
        ):
            if cleaned.get(upload):
                cleaned[field] = _upload_to_cloudinary(cleaned[upload], folder="categories/menu")[0]
        image_file = cleaned.get("upload_image")
        if image_file:
            secure_url, _, _ = _upload_to_cloudinary(image_file, folder="categories")
            cleaned["image_url"] = secure_url
        return cleaned


class ProductAdminForm(forms.ModelForm):
    upload_image = forms.ImageField(
        required=False,
        label="Upload Image to Cloudinary",
        help_text="Optional: upload image to auto-fill Image URL & Thumbnail URL.",
    )
    upload_datasheet = forms.FileField(
        required=False,
        label="Upload Datasheet (PDF)",
        help_text="Optional: upload datasheet PDF to Cloudinary to auto-fill Datasheet URL.",
    )
    upload_user_manual = forms.FileField(
        required=False,
        label="Upload User Manual (PDF)",
        help_text="Optional: upload user manual PDF to Cloudinary to auto-fill User Manual URL.",
    )
    highlights_text = forms.CharField(
        required=False,
        label="Key Highlights (one per line)",
        widget=forms.Textarea(
            attrs={"rows": 4, "placeholder": "CoreXY 500mm/s motion\nAuto bed leveling"}
        ),
        help_text=(
            "One highlight per line. The first five are shown beside the price, "
            "the others under Key features."
        ),
    )

    class Meta:
        model = Product
        exclude = ("highlights", "search_vector")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if "key_features" in self.fields:  # absent for staff who can only view
            self.fields["key_features"].help_text = (
                "Shown under Key features on the product page. One feature per line; "
                '"Name: detail" shows the name in bold. Empty: the section is hidden.'
            )
        if self.instance and self.instance.pk and isinstance(self.instance.highlights, list):
            self.fields["highlights_text"].initial = "\n".join(
                str(item) for item in self.instance.highlights if str(item).strip()
            )

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean() or {}
        image_file = cleaned.get("upload_image")
        if image_file:
            secure_url, thumb, _ = _upload_to_cloudinary(image_file, folder="products")
            cleaned["image_url"] = secure_url
            cleaned["thumbnail_url"] = thumb

        datasheet_file = cleaned.get("upload_datasheet")
        if datasheet_file:
            url, _, _ = _upload_to_cloudinary(
                datasheet_file, folder="docs", resource_type="raw"
            )
            cleaned["datasheet_url"] = url

        manual_file = cleaned.get("upload_user_manual")
        if manual_file:
            url, _, _ = _upload_to_cloudinary(
                manual_file, folder="docs", resource_type="raw"
            )
            cleaned["user_manual_url"] = url
        return cleaned

    def save(self, commit: bool = True) -> Product:
        instance = super().save(commit=False)
        raw_lines = self.cleaned_data.get("highlights_text", "")
        instance.highlights = [line.strip() for line in raw_lines.splitlines() if line.strip()]
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class ProductVariantForm(forms.ModelForm):
    class Meta:
        model = ProductVariant
        fields = "__all__"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["sku"].required = False
        self.fields["sku"].help_text = "Leave blank to auto-generate (e.g. BAM-3DP-001)."

    def clean_sku(self) -> str:
        sku = (self.cleaned_data.get("sku") or "").strip().upper()
        if sku:
            return sku
        product = self.cleaned_data.get("product") or getattr(self.instance, "product", None)
        brand_part = (
            slugify(product.brand.name).replace("-", "")[:3].upper()
            if product and getattr(product, "brand", None)
            else "AVN"
        )
        cat_part = (
            slugify(product.category.name).replace("-", "")[:3].upper()
            if product and getattr(product, "category", None)
            else "PRD"
        )
        prefix = f"{brand_part}-{cat_part}"
        seq = ProductVariant.objects.filter(sku__startswith=prefix).count() + 1
        candidate = f"{prefix}-{seq:03d}"
        while ProductVariant.objects.filter(sku=candidate).exists():
            seq += 1
            candidate = f"{prefix}-{seq:03d}"
        return candidate


class ProductVariantInline(TabularInline):
    model = ProductVariant
    form = ProductVariantForm
    extra = 1
    tab = True


class AttributeValueInline(TabularInline):
    model = AttributeValue
    extra = 1
    tab = True


class ProductKeyFactInline(TabularInline):
    model = ProductKeyFact
    extra = 0
    max_num = 4
    tab = True
    verbose_name = "key fact"
    verbose_name_plural = "key facts"
    fields = ("icon", "title", "note", "position")


class ProductFitNoteInline(TabularInline):
    model = ProductFitNote
    extra = 0
    tab = True
    verbose_name = "printer fit line"
    verbose_name_plural = "printer fit"
    fields = ("kind", "title", "note", "position")


def _filled_cells(row: dict[str, Any], *columns: str) -> dict[str, Any]:
    """The cells that hold something. Blank ones are left out, so an import never
    erases a picture, a text or the visibility that was set in the admin."""
    values: dict[str, Any] = {
        column: text for column in columns if (text := (row.get(column) or "").strip())
    }
    if active := (row.get("is_active") or "").strip().lower():
        values["is_active"] = active in {"1", "true", "yes"}
    return values


@admin.register(Brand)
class BrandAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    form = BrandAdminForm
    inlines = [MediaLinkInline]
    readonly_fields = ("logo_preview_large",)
    actions = [
        "export_selected_csv",
        "export_selected_xlsx",
        "activate_selected",
        "deactivate_selected",
    ]

    class Media:
        css = {"all": ("catalog/admin_ui.css",)}
        js = ("catalog/admin_ui.js",)
    list_display = ("logo_preview", "name", "slug", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    csv_columns = ["slug", "name", "logo_url", "description", "is_active"]
    csv_sample_row = ["bambu-lab", "Bambu Lab", "", "High-speed 3D printers", "true"]
    csv_filename_prefix = "brands"
    fields = (
        ("name", "slug"),
        ("upload_image", "logo_preview_large"),
        "logo_url",
        "description",
        "is_active",
    )

    def get_csv_row(self, obj: Brand) -> list[str]:
        return [obj.slug, obj.name, obj.logo_url, obj.description, str(obj.is_active).lower()]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        reader = csv.DictReader(io.StringIO(csv_text))
        count = 0
        errors: list[str] = []
        for idx, row in enumerate(reader, start=2):
            name = (row.get("name") or "").strip()
            slug = (row.get("slug") or "").strip() or slugify(name)
            if not name:
                errors.append(f"Row {idx}: name is required.")
                continue
            existing = Brand.objects.filter(name__iexact=name).first()
            Brand.objects.update_or_create(
                slug=existing.slug if existing else slug,
                defaults={"name": name, **_filled_cells(row, "logo_url", "description")},
            )
            count += 1
        return count, errors

    @admin.display(description="Logo")
    def logo_preview(self, obj: Brand) -> str:
        return _render_thumbnail(obj.logo_url, obj.name)

    @admin.display(description="Current Logo")
    def logo_preview_large(self, obj: Brand) -> str:
        return _render_thumbnail(obj.logo_url, obj.name, size=96)


@admin.register(Model3D)
class Model3DAdmin(ModelAdmin):
    list_display = ("name", "source")
    search_fields = ("name",)
    fields = ("name", "file_url")

    @admin.display(description="Shows")
    def source(self, obj: Model3D) -> str:
        return "Your .glb file" if obj.file_url else "Built-in drawing"

    def has_delete_permission(self, request: HttpRequest, obj: Model3D | None = None) -> bool:
        # Staff cannot create a built-in model again.
        if obj and obj.built_in:
            return False
        return super().has_delete_permission(request, obj)


@admin.register(Category)
class CategoryAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    form = CategoryAdminForm
    inlines = [MediaLinkInline]
    readonly_fields = ("image_preview_large", "menu_image_preview")
    actions = [
        "export_selected_csv",
        "export_selected_xlsx",
        "activate_selected",
        "deactivate_selected",
    ]

    class Media:
        css = {"all": ("catalog/admin_ui.css",)}
        js = ("catalog/admin_ui.js",)
    list_display = (
        "image_preview", "name", "slug", "parent", "position", "show_on_home", "model_3d",
        "is_active",
    )
    list_editable = ("position", "show_on_home", "model_3d")
    list_select_related = ("parent", "model_3d")
    list_filter = ("is_active", "show_on_home")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    csv_columns = [
        "slug",
        "name",
        "parent_slug",
        "position",
        "image_url",
        "description",
        "is_active",
        "meta_title",
        "meta_description",
    ]
    csv_sample_row = [
        "3d-printers",
        "3D Printers",
        "",
        "1",
        "",
        "Desktop & industrial printers",
        "true",
        "",
        "",
    ]
    csv_filename_prefix = "categories"
    fields = (
        ("name", "slug"),
        ("parent", "position", "is_active"),
        ("show_on_home", "model_3d"),
        ("upload_image", "image_preview_large"),
        "image_url",
        ("upload_menu_image", "menu_image_preview"),
        "menu_image_url",
        "upload_menu_turntable",
        "menu_turntable_url",
        "description",
        ("meta_title", "meta_description"),
    )

    def get_csv_row(self, obj: Category) -> list[str]:
        return [
            obj.slug,
            obj.name,
            obj.parent.slug if obj.parent else "",
            str(obj.position),
            obj.image_url,
            obj.description,
            str(obj.is_active).lower(),
            obj.meta_title,
            obj.meta_description,
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        reader = csv.DictReader(io.StringIO(csv_text))
        count = 0
        errors: list[str] = []
        for idx, row in enumerate(reader, start=2):
            name = (row.get("name") or "").strip()
            slug = (row.get("slug") or "").strip() or slugify(name)
            if not name:
                errors.append(f"Row {idx}: name is required.")
                continue
            parent_slug = (row.get("parent_slug") or "").strip()
            parent = Category.objects.filter(slug=parent_slug).first() if parent_slug else None
            if parent_slug and (parent is None or parent_slug == slug):
                errors.append(f"Row {idx}: parent category '{parent_slug}' was not found.")
                continue
            pos_raw = (row.get("position") or "0").strip()
            try:
                position = max(0, int(pos_raw)) if pos_raw else 0
            except ValueError:
                errors.append(f"Row {idx}: position must be a non-negative integer.")
                continue
            Category.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "parent": parent,
                    "position": position,
                    **_filled_cells(
                        row, "image_url", "description", "meta_title", "meta_description"
                    ),
                },
            )
            count += 1
        return count, errors

    @admin.display(description="Image")
    def image_preview(self, obj: Category) -> str:
        return _render_thumbnail(obj.image_url, obj.name)

    @admin.display(description="Current Image")
    def image_preview_large(self, obj: Category) -> str:
        return _render_thumbnail(obj.image_url, obj.name, size=96)

    @admin.display(description="Current menu picture")
    def menu_image_preview(self, obj: Category) -> str:
        return _render_thumbnail(obj.menu_image_url, obj.name, size=96)


class ProductGapsFilter(admin.SimpleListFilter):
    """Products whose page or shipping price is incomplete."""

    title = "something missing"
    parameter_name = "missing"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [
            ("picture", "No picture"),
            ("description", "No description"),
            ("seo", "No search engine title or text"),
            ("weight", "No shipping weight"),
            ("variant", "Nothing to buy (no active variant)"),
        ]

    def queryset(self, request: HttpRequest, queryset: QuerySet[Product]) -> QuerySet[Product]:
        links = MediaLink.objects.filter(is_active=True, media_asset__is_active=True)
        active = ProductVariant.objects.filter(is_active=True)
        gaps = {
            "picture": Q(image_url="")
            & ~Q(pk__in=links.filter(product__isnull=False).values("product_id")),
            "description": Q(description=""),
            "seo": Q(meta_title="") | Q(meta_description=""),
            "weight": Q(weight_grams__isnull=True),
            "variant": ~Q(pk__in=active.values("product_id")),
        }
        gap = gaps.get(self.value() or "")
        return queryset.filter(gap) if gap else queryset


class StockFilter(admin.SimpleListFilter):
    title = "stock"
    parameter_name = "stock"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [
            ("in", "In stock"),
            ("out", "Out of stock"),
            ("missing", "For sale, but no stock entered"),
            ("restock", "For sale, but low or none"),
        ]

    def queryset(self, request: HttpRequest, queryset: QuerySet[Any]) -> QuerySet[Any]:
        if self.value() in ("missing", "restock"):
            wanted = variants_for_sale_without_stock(or_low=self.value() == "restock")
            if queryset.model is Product:
                return queryset.filter(pk__in=wanted.values("product_id"))
            return queryset.filter(pk__in=wanted.values("pk"))
        if self.value() not in ("in", "out"):
            return queryset
        ids: Any = get_in_stock_variant_ids()
        if queryset.model is Product:
            ids = ProductVariant.objects.filter(pk__in=ids).values("product_id")
        in_stock = Q(pk__in=ids)
        return queryset.filter(in_stock if self.value() == "in" else ~in_stock)


class OnSaleFilter(admin.SimpleListFilter):
    title = "sale price"
    parameter_name = "sale"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [("now", "On sale now"), ("later", "Sale starts later"), ("over", "Sale has ended")]

    def queryset(
        self, request: HttpRequest, queryset: QuerySet[ProductVariant]
    ) -> QuerySet[ProductVariant]:
        now = timezone.now()
        on_sale = queryset.filter(sale_price_inr__isnull=False)
        if self.value() == "now":
            return on_sale.exclude(sale_starts_at__gt=now).exclude(sale_ends_at__lt=now)
        if self.value() == "later":
            return on_sale.filter(sale_starts_at__gt=now)
        return on_sale.filter(sale_ends_at__lt=now) if self.value() == "over" else queryset


@admin.register(Product)
class ProductAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    form = ProductAdminForm
    readonly_fields = ("image_preview_large",)

    class Media:
        css = {"all": ("catalog/admin_ui.css",)}
        js = ("catalog/admin_ui.js",)
    # The product code (000001) is the part of the SKUs before the dash (000001-01); it takes the
    # place of the PK column (show_record_pk) and the list is sorted by it.
    show_record_pk = False
    list_display = (
        "product_code",
        "image_preview",
        "name",
        "sku_codes",
        "product_type",
        "brand",
        "category",
        "live_stock",
        "is_featured",
        "is_active",
        "created_at",
    )
    list_editable = ("is_featured", "is_active")
    list_filter = (
        StockFilter,
        ProductGapsFilter,
        "product_type",
        "is_featured",
        "is_active",
        "is_bundle",
        "is_demo",
        "made_by_us",
        "brand",
        "category",
    )
    search_fields = ("name", "slug", "short_description", "variants__sku")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [
        ProductVariantInline,
        ProductMediaLinkInline,
        AttributeValueInline,
        ProductKeyFactInline,
        ProductFitNoteInline,
    ]
    actions = [
        "export_selected_csv",
        "export_selected_xlsx",
        "activate_selected",
        "deactivate_selected",
        "duplicate_products",
        "mark_made_by_us",
        "mark_not_made_by_us",
    ]
    actions_list = list(CSVAdminMixin.actions_list)
    actions_detail = [
        "view_on_storefront_action",
        "manage_variants_action",
        "duplicate_single_product_action",
    ]
    actions_row = ["view_on_storefront_action", "manage_variants_action"]
    csv_columns = [
        "product_slug",
        "product_name",
        "product_type",
        "brand",
        "category",
        "sku",
        "variant_title",
        "price_inr",
        "mrp_inr",
        "gst_rate",
        "hsn_code",
        "colour",
        "material",
        "image_url",
        "warranty_months",
        "is_featured",
        *PRODUCT_TEXT_COLUMNS,
        "colour_hex",
        *PRODUCT_ORDER_COLUMNS,
        *VARIANT_SHIPPING_COLUMNS,
        *PRODUCT_ORIGIN_COLUMNS,
        PRODUCT_MAKER_COLUMN,
    ]
    csv_sample_row = [
        "bambu-lab-p1s",
        "Bambu Lab P1S 3D Printer",
        "printer",
        "Bambu Lab",
        "3D Printers",
        "BL-P1S-STD",
        "Standard 256mm",
        "64999.00",
        "72999.00",
        "18.00",
        "8485",
        "",
        "",
        "",
        "12",
        "true",
        "",
        "",
        "",
        "",
        "",
        "",
        "38.9 x 38.9 x 45.8",
        "12950",
        "2",
        "false",
        "true",
        "",
        "",
        "",
        "",
        "China",
        "Bambu Lab, Shenzhen, China",
        "",
        "false",
    ]
    csv_filename_prefix = "products"
    fieldsets = (
        (
            "Basic Information",
            {
                "classes": ("tab",),
                "fields": (
                    ("name", "slug"),
                    ("product_type", "brand", "category"),
                    "short_description",
                    "description_heading",
                    "description",
                    "key_features",
                    "highlights_text",
                ),
            },
        ),
        (
            "Media & Resources",
            {
                "classes": ("tab",),
                "fields": (
                    ("upload_image", "image_preview_large"),
                    ("image_url", "thumbnail_url"),
                    ("upload_datasheet", "datasheet_url"),
                    ("upload_user_manual", "user_manual_url"),
                    "video_url",
                    "model_3d_url",
                ),
            },
        ),
        (
            "Shipping & Warranty",
            {
                "classes": ("tab",),
                "fields": (
                    ("made_to_order", "lead_time_days"),
                    ("personal_text_label", "personal_text_max"),
                    ("warranty_months", "min_order_quantity"),
                    ("weight_grams", "dimensions_cm"),
                    "country_of_origin",
                    "made_by_us",
                    "manufacturer",
                    "packer_importer",
                ),
            },
        ),
        (
            "Visibility & Bundles",
            {
                "classes": ("tab",),
                "fields": (
                    ("is_active", "is_featured", "is_bundle", "bundle_discount_percent", "is_demo"),
                ),
            },
        ),
        (
            "SEO",
            {
                "classes": ("tab",),
                "fields": (("meta_title", "meta_description"),),
            },
        ),
    )

    @staticmethod
    def _first_sku() -> Subquery:
        variants = ProductVariant.objects.filter(product=OuterRef("pk"))
        return Subquery(variants.order_by("sku").values("sku")[:1])

    def get_queryset(self, request: HttpRequest) -> QuerySet[Product]:
        products = super().get_queryset(request).annotate(first_sku=self._first_sku())
        return products.prefetch_related("variants", "media_links__media_asset")

    def get_ordering(self, request: HttpRequest) -> list[Any]:
        # The subquery itself, not "first_sku": Django also sorts the product pick lists on other
        # admin screens with this ordering, on a query that get_queryset never annotated.
        # Products without SKUs (new drafts) come last.
        return [self._first_sku().asc(nulls_last=True), "pk"]

    @action(description="Export All CSV", url_path="export-all-csv", permissions=["view"])
    def export_all_csv_action(self, request: HttpRequest) -> HttpResponse:
        resp = HttpResponse(export_products_csv(), content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="avn_nexora_products.csv"'
        return resp

    def get_csv_row(self, obj: Product) -> list[str]:
        v = obj.variants.first()
        return [
            obj.slug,
            obj.name,
            obj.product_type,
            obj.brand.name,
            obj.category.name,
            v.sku if v else "",
            v.title if v else "",
            str(v.price_inr) if v else "",
            str(v.mrp_inr) if (v and v.mrp_inr is not None) else "",
            str(v.gst_rate) if v else "18.00",
            v.hsn_code if v else "",
            v.colour if v else "",
            v.material if v else "",
            obj.image_url,
            str(obj.warranty_months),
            "true" if obj.is_featured else "false",
            *(getattr(obj, column) for column in PRODUCT_TEXT_COLUMNS),
            v.colour_hex if v else "",
            *product_order_cells(obj, v),
            *variant_shipping_cells(v),
            *(getattr(obj, column) for column in PRODUCT_ORIGIN_COLUMNS),
            "true" if obj.made_by_us else "false",
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        result = import_products_csv(csv_text=csv_text, actor=request.user)
        errors = [f"Row {e['row']}: {e['error']}" for e in result.get("errors", [])]
        return int(result.get("imported", 0)), errors

    def _clone_product(self, src: Product) -> Product:
        with transaction.atomic():
            suffix = 1
            base_slug = f"{src.slug}-copy"
            new_slug = base_slug
            while Product.objects.filter(slug=new_slug).exists():
                suffix += 1
                new_slug = f"{base_slug}-{suffix}"
            copy = Product.objects.create(
                name=f"{src.name} (Copy)",
                slug=new_slug,
                product_type=src.product_type,
                brand=src.brand,
                category=src.category,
                short_description=src.short_description,
                description_heading=src.description_heading,
                description=src.description,
                key_features=src.key_features,
                image_url=src.image_url,
                thumbnail_url=src.thumbnail_url,
                datasheet_url=src.datasheet_url,
                user_manual_url=src.user_manual_url,
                video_url=src.video_url,
                model_3d_url=src.model_3d_url,
                highlights=list(src.highlights or []),
                warranty_months=src.warranty_months,
                lead_time_days=src.lead_time_days,
                made_to_order=src.made_to_order,
                personal_text_label=src.personal_text_label,
                personal_text_max=src.personal_text_max,
                min_order_quantity=src.min_order_quantity,
                weight_grams=src.weight_grams,
                dimensions_cm=src.dimensions_cm,
                country_of_origin=src.country_of_origin,
                made_by_us=src.made_by_us,
                manufacturer=src.manufacturer,
                packer_importer=src.packer_importer,
                is_featured=False,
                is_active=False,
                is_bundle=src.is_bundle,
                bundle_discount_percent=src.bundle_discount_percent,
                meta_title=src.meta_title,
                meta_description=src.meta_description,
            )
            variants: dict[int, ProductVariant] = {}
            for var in src.variants.all():
                sku_idx = 1
                new_sku = f"{var.sku}-COPY"
                while ProductVariant.objects.filter(sku=new_sku).exists():
                    sku_idx += 1
                    new_sku = f"{var.sku}-COPY{sku_idx}"
                variants[var.pk] = ProductVariant.objects.create(
                    product=copy,
                    sku=new_sku,
                    title=var.title,
                    price_inr=var.price_inr,
                    mrp_inr=var.mrp_inr,
                    sale_price_inr=var.sale_price_inr,
                    sale_starts_at=var.sale_starts_at,
                    sale_ends_at=var.sale_ends_at,
                    gst_rate=var.gst_rate,
                    hsn_code=var.hsn_code,
                    colour=var.colour,
                    colour_hex=var.colour_hex,
                    material=var.material,
                    weight_grams=var.weight_grams,
                    dimensions_cm=var.dimensions_cm,
                    is_active=var.is_active,
                )
            copy.media_links.all().delete()  # made from image_url; the gallery below has it too
            for link in src.media_links.all():
                MediaLink.objects.create(
                    product=copy,
                    variant=variants.get(link.variant_id) if link.variant_id else None,
                    media_asset=link.media_asset,
                    media_role=link.media_role,
                    alt_text=link.alt_text,
                    position=link.position,
                    is_primary=link.is_primary,
                    is_active=link.is_active,
                )
            for attr in src.attributes.all():
                AttributeValue.objects.create(
                    product=copy, definition=attr.definition, value=attr.value
                )
            for fact in src.key_facts.all():
                ProductKeyFact.objects.create(
                    product=copy, icon=fact.icon, title=fact.title, note=fact.note,
                    position=fact.position,
                )
            for line in src.printer_fit.all():
                ProductFitNote.objects.create(
                    product=copy, kind=line.kind, title=line.title, note=line.note,
                    position=line.position,
                )
            return copy

    def has_duplicate_permission(self, request: HttpRequest, object_id: Any = None) -> bool:
        return self.has_add_permission(request)

    @action(description="View on Storefront", url_path="view-storefront", permissions=["view"])
    def view_on_storefront_action(self, request: HttpRequest, object_id: str) -> HttpResponse:
        product = self.get_object(request, object_id)
        base = getattr(settings, "FRONTEND_URL", "http://localhost").rstrip("/")
        if not product:
            return HttpResponseRedirect(base)
        return HttpResponseRedirect(f"{base}/products/{product.slug}")

    @action(description="Manage Variants", url_path="manage-variants", permissions=["view"])
    def manage_variants_action(self, request: HttpRequest, object_id: str) -> HttpResponse:
        url = (
            reverse("admin:catalog_productvariant_changelist")
            + f"?product__id__exact={object_id}"
        )
        return HttpResponseRedirect(url)

    @action(
        description="Duplicate Product",
        url_path="duplicate-product",
        permissions=["duplicate"],
    )
    def duplicate_single_product_action(
        self, request: HttpRequest, object_id: str
    ) -> HttpResponse:
        product = self.get_object(request, object_id)
        if not product:
            return HttpResponseRedirect(reverse("admin:catalog_product_changelist"))
        copy = self._clone_product(product)
        messages.success(request, f"Created draft copy '{copy.name}'.")
        return HttpResponseRedirect(reverse("admin:catalog_product_change", args=[copy.pk]))

    @admin.action(description="Duplicate selected products & variants", permissions=["add"])
    def duplicate_products(self, request: HttpRequest, queryset: QuerySet[Product]) -> None:
        cloned = 0
        for src in queryset:
            self._clone_product(src)
            cloned += 1
        messages.success(request, f"Duplicated {cloned} product(s) (saved as inactive drafts).")

    @admin.action(description="Made by us: tick for selected", permissions=["change"])
    def mark_made_by_us(self, request: HttpRequest, queryset: QuerySet[Product]) -> None:
        self._set_maker(request, queryset, True)

    @admin.action(description="Made by us: untick for selected", permissions=["change"])
    def mark_not_made_by_us(self, request: HttpRequest, queryset: QuerySet[Product]) -> None:
        self._set_maker(request, queryset, False)

    @transaction.atomic
    def _set_maker(self, request: HttpRequest, queryset: QuerySet[Product], ours: bool) -> None:
        slugs = list(
            Product.objects.filter(pk__in=queryset.values("pk"))
            .exclude(made_by_us=ours)
            .values_list("slug", flat=True)
        )
        Product.objects.filter(slug__in=slugs).update(made_by_us=ours, updated_at=timezone.now())
        if slugs:
            record_audit_event(
                action="update",
                model_name="catalog.Product",
                object_id="bulk",
                actor=request.user,
                new_values={"made_by_us": ours, "products": sorted(slugs)},
            )
        messages.success(request, f"Changed {len(slugs)} product(s).")

    def save_model(self, request: HttpRequest, obj: Product, form: Any, change: bool) -> None:
        super().save_model(request, obj, form, change)
        texts = {
            Seller.PLACE_PRODUCTS: [
                "" if obj.made_by_us else obj.manufacturer,  # not shown when made by us
                obj.packer_importer,
            ],
            None: [
                obj.name,
                obj.short_description,
                obj.description_heading,
                obj.description,
                obj.key_features,
                *(str(item) for item in obj.highlights or []),
                obj.meta_title,
                obj.meta_description,
            ],
        }
        for warning in legal_name_warnings(texts):
            messages.warning(request, warning)

    @admin.display(description="Code", ordering="first_sku")
    def product_code(self, obj: Product) -> str:
        """000001 for SKUs 000001-01, 000001-02; "—" without SKUs or when they disagree."""
        codes = {v.sku.rsplit("-", 1)[0] for v in obj.variants.all()}
        return codes.pop() if len(codes) == 1 else "—"

    @admin.display(description="SKU(s)")
    def sku_codes(self, obj: Product) -> str:
        variants = list(obj.variants.all())
        if not variants:
            return "—"
        shown = ", ".join(v.sku for v in variants[:3])
        if len(variants) > 3:
            return f"{shown} (+{len(variants) - 3})"
        return shown

    @admin.display(description="Stock")
    def live_stock(self, obj: Product) -> str:
        variant_ids = [v.pk for v in obj.variants.all()]
        if not variant_ids:
            return _render_stock_badge(0)
        if obj.made_to_order:
            return "Printed to order"
        stock_map = get_stock_status_map(variant_ids)
        available = sum(int(stock_map.get(vid, {}).get("available", 0)) for vid in variant_ids)
        return _render_stock_badge(available)

    @admin.display(description="Image")
    def image_preview(self, obj: Product) -> str:
        url = (
            obj.thumbnail_url
            or obj.image_url
            or next((m.thumb_url or m.image_url for m in obj.gallery()), "")
        )
        return _render_thumbnail(url, obj.name)

    @admin.display(description="Current Thumbnail")
    def image_preview_large(self, obj: Product) -> str:
        url = (
            obj.thumbnail_url
            or obj.image_url
            or next((m.thumb_url or m.image_url for m in obj.gallery()), "")
        )
        return _render_thumbnail(url, obj.name, size=96)


class VariantAttributeValueInlineForm(forms.ModelForm):
    class Meta:
        model = VariantAttributeValue
        fields = ("attribute", "value")

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean() or {}
        attribute = cleaned.get("attribute")
        value = cleaned.get("value")
        if attribute is not None and value not in (None, ""):
            cleaned["value"] = validate_attribute_value(attribute, value)
        return cleaned


class VariantAttributeValueInline(TabularInline):
    model = VariantAttributeValue
    form = VariantAttributeValueInlineForm
    extra = 1
    autocomplete_fields = ("attribute",)


@admin.register(ProductVariant)
class ProductVariantAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    form = ProductVariantForm
    inlines = [VariantAttributeValueInline]
    list_display = (
        "sku",
        "product",
        "title",
        "price_inr",
        "mrp_inr",
        "sale_price_inr",
        "live_stock",
        "b2b_tiers_link",
        "gst_rate",
        "hsn_code",
        "is_active",
    )
    list_editable = ("is_active",)
    list_filter = (StockFilter, OnSaleFilter, "is_active", "gst_rate", "material", "colour")
    search_fields = ("sku", "title", "product__name", "colour", "material", "hsn_code")
    actions = [
        "export_selected_csv",
        "export_selected_xlsx",
        "activate_selected",
        "deactivate_selected",
        "bulk_discount_action",
        "quick_stock_adjust_action",
    ]
    csv_columns = [
        "sku",
        "product_slug",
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
    csv_sample_row = [
        "BL-P1S-STD",
        "bambu-lab-p1s",
        "Standard 256mm",
        "64999.00",
        "72999.00",
        "18.00",
        "8477",
        "Black",
        "#18181B",
        "",
        "true",
    ]
    csv_filename_prefix = "variants"

    def get_queryset(self, request: HttpRequest) -> QuerySet[ProductVariant]:
        return super().get_queryset(request).select_related("product")

    def get_csv_row(self, obj: ProductVariant) -> list[str]:
        return [
            obj.sku,
            obj.product.slug,
            obj.title,
            str(obj.price_inr),
            str(obj.mrp_inr) if obj.mrp_inr is not None else "",
            str(obj.gst_rate),
            obj.hsn_code,
            obj.colour,
            obj.colour_hex,
            obj.material,
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        reader = csv.DictReader(io.StringIO(csv_text))
        count = 0
        errors: list[str] = []
        for idx, row in enumerate(reader, start=2):
            sku = (row.get("sku") or "").strip()
            prod_slug = (row.get("product_slug") or "").strip()
            if not sku or not prod_slug:
                errors.append(f"Row {idx}: sku and product_slug are required.")
                continue
            product = Product.objects.filter(slug=prod_slug).first()
            if not product:
                errors.append(f"Row {idx}: product '{prod_slug}' not found.")
                continue
            try:
                price_inr = Decimal((row.get("price_inr") or "").strip())
                mrp_raw = (row.get("mrp_inr") or "").strip()
                mrp_inr = Decimal(mrp_raw) if mrp_raw else None
                gst_raw = (row.get("gst_rate") or "").strip()
                gst_rate = Decimal(gst_raw or "18.00")
            except InvalidOperation:
                errors.append(f"Row {idx}: invalid decimal in price_inr/mrp_inr/gst_rate.")
                continue
            cells = _filled_cells(row, "title", "hsn_code", "colour", "colour_hex", "material")
            if "hsn_code" not in cells and not ProductVariant.objects.filter(sku=sku).exists():
                errors.append(f"Row {idx}: hsn_code is required for a new SKU.")
                continue
            if mrp_inr is not None:
                cells["mrp_inr"] = mrp_inr
            if gst_raw:
                cells["gst_rate"] = gst_rate
            values = {"product": product, "price_inr": price_inr, **cells}
            ProductVariant.objects.update_or_create(
                sku=sku,
                defaults=values,
                create_defaults={"title": "Standard", **values},
            )
            count += 1
        return count, errors

    @admin.display(description="B2B Tiers")
    def b2b_tiers_link(self, obj: ProductVariant) -> str:
        url = reverse("admin:b2b_bulkpricetier_changelist") + f"?variant_id={obj.pk}"
        return format_html(
            '<a href="{}" style="color:#0891b2;font-weight:600;">Manage Tiers</a>', url
        )

    @admin.action(
        description="Apply percentage discount from MRP / adjust prices", permissions=["change"]
    )
    def bulk_discount_action(
        self, request: HttpRequest, queryset: QuerySet[ProductVariant]
    ) -> HttpResponse | None:
        if request.POST.get("apply"):
            mode = request.POST.get("mode", "discount_from_mrp")
            try:
                percent = Decimal((request.POST.get("percent") or "0").strip())
            except InvalidOperation:
                messages.error(request, "Invalid percentage value.")
                return None
            updated = 0
            old_prices: dict[str, str] = {}
            new_prices: dict[str, str] = {}
            for variant in queryset:
                if mode == "discount_from_mrp" and variant.mrp_inr:
                    new_price = (
                        variant.mrp_inr * (Decimal("100") - percent) / Decimal("100")
                    ).quantize(Decimal("0.01"))
                elif mode == "adjust_percent":
                    new_price = (
                        variant.price_inr * (Decimal("100") + percent) / Decimal("100")
                    ).quantize(Decimal("0.01"))
                else:
                    continue
                if new_price > 0 and (variant.mrp_inr is None or new_price <= variant.mrp_inr):
                    old_prices[variant.sku] = str(variant.price_inr)
                    new_prices[variant.sku] = str(new_price)
                    variant.price_inr = new_price
                    variant.save(update_fields=["price_inr"])
                    updated += 1
            if updated:
                record_audit_event(  # transaction-ok: Django admin's own transaction
                    action="bulk_price_change",
                    model_name="catalog.ProductVariant",
                    object_id="bulk",
                    actor=request.user,
                    old_values=old_prices,
                    new_values=new_prices,
                )
            messages.success(request, f"Updated pricing for {updated} variant(s).")
            return None
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "queryset": queryset.select_related("product"),
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "title": "Bulk Price & Discount Adjustment",
        }
        return TemplateResponse(request, "admin/catalog/bulk_discount.html", context)

    @admin.action(description="Quick adjust warehouse stock", permissions=["change"])
    def quick_stock_adjust_action(
        self, request: HttpRequest, queryset: QuerySet[ProductVariant]
    ) -> HttpResponse | None:
        if request.POST.get("apply"):
            try:
                warehouse_id = int(request.POST.get("warehouse_id", "0"))
                delta = int(request.POST.get("quantity_delta", "0"))
            except ValueError:
                messages.error(request, "Warehouse and quantity delta must be valid integers.")
                return None
            reason = (request.POST.get("reason") or "Admin quick restock").strip()
            adjusted = waiting = 0
            for variant in queryset:
                try:
                    change = request_stock_change(
                        variant_id=variant.pk,
                        warehouse_id=warehouse_id,
                        quantity_delta=delta,
                        reason=reason,
                        actor=request.user,
                    )
                    if getattr(change, "status", "") == "pending":
                        waiting += 1
                    else:
                        adjusted += 1
                except Exception as exc:
                    messages.error(request, f"{variant.sku}: {exc}")
            if adjusted:
                messages.success(request, f"Adjusted stock for {adjusted} variant(s).")
            if waiting:
                messages.warning(
                    request,
                    f"The stock of {waiting} variant(s) has not changed yet. A change of more than "
                    f"{settings.STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT} units waits for a second "
                    "person, who approves it under Stock Adjustments.",
                )
            return None
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "queryset": queryset.select_related("product"),
            "warehouses": list_active_warehouses(),
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "limit": settings.STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT,
            "title": "Quick Warehouse Stock Adjust",
        }
        return TemplateResponse(request, "admin/catalog/quick_stock_adjust.html", context)

    @admin.display(description="SKU(s)")
    def sku_codes(self, obj: Product) -> str:
        variants = list(obj.variants.all())
        if not variants:
            return "—"
        shown = ", ".join(v.sku for v in variants[:3])
        if len(variants) > 3:
            return f"{shown} (+{len(variants) - 3})"
        return shown

    @admin.display(description="Stock")
    def live_stock(self, obj: ProductVariant) -> str:
        if obj.product.made_to_order:
            return "Printed to order"
        stock_map = get_stock_status_map([obj.pk])
        avail = int(stock_map.get(obj.pk, {}).get("available", 0))
        return _render_stock_badge(avail)


class AttributeOptionInline(TabularInline):
    model = AttributeOption
    extra = 1
    fields = ("code", "label", "value", "colour_hex", "position", "is_active")


class AttributeValueAdminForm(forms.ModelForm):
    class Meta:
        model = AttributeValue
        fields = "__all__"

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean() or {}
        definition = cleaned.get("definition")
        value = cleaned.get("value")
        if definition is not None and value not in (None, ""):
            cleaned["value"] = validate_attribute_value(definition, value)
        return cleaned


@admin.register(AttributeGroup)
class AttributeGroupAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("code", "name", "position", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("code", "name", "description")
    ordering = ("position", "name")
    csv_columns = ["code", "name", "description", "position", "is_active"]
    csv_sample_row = [
        "technical-specifications",
        "Technical Specifications",
        "Core technical specifications",
        "20",
        "true",
    ]
    csv_filename_prefix = "attribute_groups"

    def get_csv_row(self, obj: AttributeGroup) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.description,
            str(obj.position),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_attribute_csv_text("groups", csv_text)


@admin.register(AttributeDefinition)
class AttributeDefinitionAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    inlines = [AttributeOptionInline]
    list_display = (
        "code",
        "name",
        "group",
        "product_type",
        "data_type",
        "unit",
        "is_filterable",
        "is_comparable",
        "is_variant_attribute",
        "is_visible",
        "is_active",
        "position",
    )
    list_filter = (
        "group",
        "data_type",
        "product_type",
        "is_filterable",
        "is_searchable",
        "is_comparable",
        "is_variant_attribute",
        "is_visible",
        "is_active",
    )
    search_fields = ("name", "code", "description")
    ordering = ("position", "sort_order", "name")
    csv_columns = [
        "code",
        "name",
        "group_code",
        "description",
        "data_type",
        "unit",
        "default_value",
        "validation_rules",
        "is_filterable",
        "is_searchable",
        "is_comparable",
        "is_variant_attribute",
        "is_visible",
        "is_active",
        "position",
    ]
    csv_sample_row = [
        "technology",
        "Printing Technology",
        "technical-specifications",
        "Additive manufacturing technology",
        "single_select",
        "",
        "FDM",
        "{}",
        "true",
        "true",
        "true",
        "false",
        "true",
        "true",
        "10",
    ]
    csv_filename_prefix = "attribute_definitions"

    def get_queryset(self, request: HttpRequest) -> QuerySet[AttributeDefinition]:
        return super().get_queryset(request).select_related("group")

    def get_csv_row(self, obj: AttributeDefinition) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.group.code if obj.group else "",
            obj.description,
            obj.data_type,
            obj.unit,
            obj.default_value,
            json.dumps(obj.validation_rules or {}),
            str(obj.is_filterable).lower(),
            str(obj.is_searchable).lower(),
            str(obj.is_comparable).lower(),
            str(obj.is_variant_attribute).lower(),
            str(obj.is_visible).lower(),
            str(obj.is_active).lower(),
            str(obj.position),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_attribute_csv_text("definitions", csv_text)


@admin.register(AttributeOption)
class AttributeOptionAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("attribute", "code", "label", "value", "colour_hex", "position", "is_active")
    list_filter = ("is_active", "attribute")
    search_fields = ("code", "label", "value", "attribute__code", "attribute__name")
    autocomplete_fields = ("attribute",)
    csv_columns = [
        "attribute_code",
        "code",
        "label",
        "value",
        "colour_hex",
        "position",
        "is_active",
    ]
    csv_sample_row = ["technology", "fdm", "FDM", "FDM", "", "10", "true"]
    csv_filename_prefix = "attribute_options"

    def get_queryset(self, request: HttpRequest) -> QuerySet[AttributeOption]:
        return super().get_queryset(request).select_related("attribute")

    def get_csv_row(self, obj: AttributeOption) -> list[str]:
        return [
            obj.attribute.code,
            obj.code,
            obj.label,
            obj.value,
            obj.colour_hex,
            str(obj.position),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_attribute_csv_text("options", csv_text)


@admin.register(ProductTypeAttribute)
class ProductTypeAttributeAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("product_type", "attribute", "is_required", "position", "is_active")
    list_filter = ("product_type", "is_required", "is_active")
    search_fields = ("product_type", "attribute__code", "attribute__name")
    autocomplete_fields = ("attribute",)
    csv_columns = ["product_type", "attribute_code", "is_required", "position", "is_active"]
    csv_sample_row = ["printer", "technology", "true", "10", "true"]
    csv_filename_prefix = "product_type_attributes"

    def get_queryset(self, request: HttpRequest) -> QuerySet[ProductTypeAttribute]:
        return super().get_queryset(request).select_related("attribute")

    def get_csv_row(self, obj: ProductTypeAttribute) -> list[str]:
        return [
            obj.product_type,
            obj.attribute.code,
            str(obj.is_required).lower(),
            str(obj.position),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_attribute_csv_text("mappings", csv_text)


@admin.register(AttributeValue)
class AttributeValueAdmin(CSVAdminMixin, ModelAdmin):
    form = AttributeValueAdminForm
    list_display = ("product", "definition", "value", "updated_at")
    list_filter = ("definition__group", "definition__product_type")
    search_fields = (
        "product__name",
        "product__slug",
        "definition__code",
        "definition__name",
        "value",
    )
    autocomplete_fields = ("product", "definition")
    csv_columns = ["product_slug", "attribute_code", "value"]
    csv_sample_row = ["avn-nexora-pla-filament", "diameter", "1.75"]
    csv_filename_prefix = "product_attribute_values"

    def get_queryset(self, request: HttpRequest) -> QuerySet[AttributeValue]:
        return super().get_queryset(request).select_related("product", "definition")

    def get_csv_row(self, obj: AttributeValue) -> list[str]:
        return [obj.product.slug, obj.definition.code, obj.value]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_attribute_csv_text("product_values", csv_text)


@admin.register(VariantAttributeValue)
class VariantAttributeValueAdmin(CSVAdminMixin, ModelAdmin):
    form = VariantAttributeValueInlineForm
    list_display = ("variant", "attribute", "value", "updated_at")
    list_filter = ("attribute__group",)
    search_fields = ("variant__sku", "attribute__code", "attribute__name", "value")
    autocomplete_fields = ("variant", "attribute")
    csv_columns = ["variant_sku", "attribute_code", "value"]
    csv_sample_row = ["AVN-PLAP-001", "finish", "Matte"]
    csv_filename_prefix = "variant_attribute_values"

    def get_queryset(self, request: HttpRequest) -> QuerySet[VariantAttributeValue]:
        return super().get_queryset(request).select_related("variant", "attribute")

    def get_csv_row(self, obj: VariantAttributeValue) -> list[str]:
        return [obj.variant.sku, obj.attribute.code, obj.value]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_attribute_csv_text("variant_values", csv_text)


class CompatibilityRuleAdminForm(forms.ModelForm):
    class Meta:
        model = CompatibilityRule
        fields = "__all__"

    def clean_conditions(self) -> dict[str, Any]:
        return validate_rule_conditions(self.cleaned_data.get("conditions"))


@admin.register(CompatibilityType)
class CompatibilityTypeAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("code", "name", "is_symmetric", "is_active", "updated_at")
    list_filter = ("is_symmetric", "is_active")
    search_fields = ("code", "name", "description")
    csv_columns = ["code", "name", "description", "is_symmetric", "is_active"]
    csv_sample_row = [
        "compatible_with",
        "Compatible With",
        "General bidirectional compatibility",
        "true",
        "true",
    ]
    csv_filename_prefix = "compatibility_types"

    def get_csv_row(self, obj: CompatibilityType) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.description,
            str(obj.is_symmetric).lower(),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_compatibility_csv_text("types", csv_text)


@admin.register(ProductCompatibility)
class ProductCompatibilityAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "source_product",
        "compatibility_type",
        "target_product",
        "verification_status",
        "verification_source",
        "is_active",
        "updated_at",
    )
    list_filter = ("verification_status", "is_active", "compatibility_type")
    search_fields = (
        "source_product__name",
        "source_product__slug",
        "target_product__name",
        "target_product__slug",
        "verification_source",
    )
    autocomplete_fields = ("source_product", "target_product", "verified_by")
    actions = [
        "mark_verified",
        "mark_rejected",
        "export_selected_csv",
        "export_selected_xlsx",
        "activate_selected",
        "deactivate_selected",
    ]
    csv_columns = [
        "source_product_slug",
        "target_product_slug",
        "compatibility_type_code",
        "verification_status",
        "verification_source",
        "notes",
        "is_active",
    ]
    csv_sample_row = [
        "bambu-lab-a1",
        "avn-nexora-pla-filament",
        "compatible_with",
        "pending",
        "Official manufacturer specification",
        "Verified sample",
        "false",
    ]
    csv_filename_prefix = "product_compatibilities"

    def get_queryset(self, request: HttpRequest) -> QuerySet[ProductCompatibility]:
        return super().get_queryset(request).select_related(
            "source_product", "target_product", "compatibility_type"
        )

    def get_csv_row(self, obj: ProductCompatibility) -> list[str]:
        return [
            obj.source_product.slug,
            obj.target_product.slug,
            obj.compatibility_type.code if obj.compatibility_type else "compatible_with",
            obj.verification_status,
            obj.verification_source,
            obj.notes,
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_compatibility_csv_text("product_compatibilities", csv_text)

    @admin.action(description="Verify selected compatibility records", permissions=["change"])
    def mark_verified(
        self, request: HttpRequest, queryset: QuerySet[ProductCompatibility]
    ) -> None:
        count = 0
        for item in queryset:
            verify_product_compatibility(
                item,
                verification_status=VerificationStatusChoices.VERIFIED,
                verification_source=item.verification_source or "Admin verification",
                actor=request.user,
            )
            count += 1
        messages.success(request, f"Verified {count} product compatibility record(s).")

    @admin.action(description="Reject selected compatibility records", permissions=["change"])
    def mark_rejected(
        self, request: HttpRequest, queryset: QuerySet[ProductCompatibility]
    ) -> None:
        count = 0
        for item in queryset:
            verify_product_compatibility(
                item,
                verification_status=VerificationStatusChoices.REJECTED,
                verification_source=item.verification_source or "Admin rejection",
                actor=request.user,
            )
            count += 1
        messages.success(request, f"Rejected {count} product compatibility record(s).")


@admin.register(VariantCompatibility)
class VariantCompatibilityAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "source_variant",
        "compatibility_type",
        "target_variant",
        "verification_status",
        "verification_source",
        "is_active",
        "updated_at",
    )
    list_filter = ("verification_status", "is_active", "compatibility_type")
    search_fields = (
        "source_variant__sku",
        "target_variant__sku",
        "verification_source",
    )
    autocomplete_fields = ("source_variant", "target_variant", "verified_by")
    actions = [
        "mark_verified",
        "mark_rejected",
        "export_selected_csv",
        "export_selected_xlsx",
        "activate_selected",
        "deactivate_selected",
    ]
    csv_columns = [
        "source_variant_sku",
        "target_variant_sku",
        "compatibility_type_code",
        "verification_status",
        "verification_source",
        "notes",
        "is_active",
    ]
    csv_sample_row = [
        "AVN-DRAFT-0040",
        "AVN-PLAP-001",
        "compatible_with",
        "pending",
        "Internal physical compatibility testing",
        "",
        "false",
    ]
    csv_filename_prefix = "variant_compatibilities"

    def get_queryset(self, request: HttpRequest) -> QuerySet[VariantCompatibility]:
        return super().get_queryset(request).select_related(
            "source_variant", "target_variant", "compatibility_type"
        )

    def get_csv_row(self, obj: VariantCompatibility) -> list[str]:
        return [
            obj.source_variant.sku,
            obj.target_variant.sku,
            obj.compatibility_type.code,
            obj.verification_status,
            obj.verification_source,
            obj.notes,
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_compatibility_csv_text("variant_compatibilities", csv_text)

    @admin.action(
        description="Verify selected variant compatibility records", permissions=["change"]
    )
    def mark_verified(
        self, request: HttpRequest, queryset: QuerySet[VariantCompatibility]
    ) -> None:
        count = 0
        for item in queryset:
            verify_variant_compatibility(
                item,
                verification_status=VerificationStatusChoices.VERIFIED,
                verification_source=item.verification_source or "Admin verification",
                actor=request.user,
            )
            count += 1
        messages.success(request, f"Verified {count} variant compatibility record(s).")

    @admin.action(
        description="Reject selected variant compatibility records", permissions=["change"]
    )
    def mark_rejected(
        self, request: HttpRequest, queryset: QuerySet[VariantCompatibility]
    ) -> None:
        count = 0
        for item in queryset:
            verify_variant_compatibility(
                item,
                verification_status=VerificationStatusChoices.REJECTED,
                verification_source=item.verification_source or "Admin rejection",
                actor=request.user,
            )
            count += 1
        messages.success(request, f"Rejected {count} variant compatibility record(s).")


@admin.register(CompatibilityRule)
class CompatibilityRuleAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    form = CompatibilityRuleAdminForm
    list_display = (
        "code",
        "name",
        "source_product_type",
        "target_product_type",
        "compatibility_type",
        "priority",
        "is_active",
    )
    list_filter = ("source_product_type", "target_product_type", "compatibility_type", "is_active")
    search_fields = ("code", "name", "description")
    csv_columns = [
        "code",
        "name",
        "description",
        "source_product_type",
        "target_product_type",
        "compatibility_type_code",
        "conditions",
        "priority",
        "is_active",
    ]
    csv_sample_row = [
        "fdm-printer-filament-match",
        "FDM Printer & Filament Match",
        "Matches FDM printers with filament material",
        "printer",
        "filament",
        "material_for",
        '{"source_attr": "technology", "operator": "eq", "value": "FDM"}',
        "10",
        "true",
    ]
    csv_filename_prefix = "compatibility_rules"

    def get_queryset(self, request: HttpRequest) -> QuerySet[CompatibilityRule]:
        return super().get_queryset(request).select_related("compatibility_type")

    def get_csv_row(self, obj: CompatibilityRule) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.description,
            obj.source_product_type,
            obj.target_product_type,
            obj.compatibility_type.code,
            json.dumps(obj.conditions),
            str(obj.priority),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_compatibility_csv_text("rules", csv_text)


@admin.register(BundleItem)
class BundleItemAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("bundle_product", "variant", "quantity")
    search_fields = ("bundle_product__name", "variant__sku")


# taggit's own page merges tags for every staff account: it only checks the sign-in (PROD-106).
admin.site.unregister(Tag)


@admin.register(Tag)
class ProtectedTagAdmin(TagAdmin):
    def has_merge_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """A merge moves products to another tag, and may create it."""
        return self.has_add_permission(request) and self.has_change_permission(request)

    @admin.action(description="Merge selected tags", permissions=["merge"])
    def render_tag_form(self, request: HttpRequest, queryset: QuerySet[Tag]) -> Any:
        return super().render_tag_form(request, queryset)

    def merge_tags_view(self, request: HttpRequest) -> Any:
        if not self.has_merge_permission(request):
            raise PermissionDenied
        return super().merge_tags_view(request)


class VariantPriceForm(forms.ModelForm):
    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        variant, since = data.get("variant"), data.get("since")
        if variant and since:
            now = variant.selling_prices.first()
            if now is not None and since >= now.since:
                raise forms.ValidationError(
                    "Enter a day before the present price began. To change the present price, "
                    "edit the product."
                )
        return data


@admin.register(VariantPrice)
class VariantPriceAdmin(ModelAdmin):
    """The shop writes it. A superuser can add an earlier price that it does not know of."""

    form = VariantPriceForm
    list_display = ("variant", "price_inr", "since")
    list_filter = ("since",)
    list_select_related = ("variant",)
    search_fields = ("variant__sku", "variant__product__name")
    autocomplete_fields = ("variant",)

    def has_change_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False

    def save_model(self, request: HttpRequest, obj: VariantPrice, form: Any, change: bool) -> None:
        super().save_model(request, obj, form, change)
        record_audit_event(  # transaction-ok: Django admin's own transaction
            action="create",
            model_name="catalog.VariantPrice",
            object_id=str(obj.pk),
            actor=request.user,
            new_values={
                "sku": obj.variant.sku,
                "price_inr": str(obj.price_inr),
                "since": obj.since.isoformat(),
            },
        )


@admin.register(StockAlert)
class StockAlertAdmin(ModelAdmin):
    """Who asked to be told that a variant is back. Read only: the shop and the worker write it."""

    list_display = ("email", "variant", "created_at", "notified_at")
    list_filter = (("notified_at", admin.EmptyFieldListFilter), "created_at")
    list_select_related = ("variant",)
    search_fields = ("email", "variant__sku", "variant__product__name")
    readonly_fields = ("variant", "email", "created_at", "notified_at")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False
