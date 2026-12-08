from __future__ import annotations

from django.contrib import admin
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from common.admin_mixins import ActiveToggleMixin, CSVAdminMixin
from media_master.csv_io import import_media_csv_text
from media_master.models import (
    BrandMedia,
    CategoryMedia,
    MediaAsset,
    MediaAssetTag,
    MediaFolder,
    MediaTag,
    MediaTransformation,
    MediaUploadHistory,
    ProductMedia,
    VariantMedia,
)


class MediaCSVAdminMixin(CSVAdminMixin):
    media_csv_type: str = ""

    def handle_csv_import(self, request: HttpRequest, csv_text: str) -> tuple[int, list[str]]:
        return import_media_csv_text(self.media_csv_type, csv_text, actor=request.user)


@admin.register(MediaFolder)
class MediaFolderAdmin(ActiveToggleMixin, MediaCSVAdminMixin, ModelAdmin):
    media_csv_type = "media_folders"
    list_display = ("code", "name", "folder_path", "parent_folder", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name", "folder_path")


@admin.register(MediaAsset)
class MediaAssetAdmin(ActiveToggleMixin, MediaCSVAdminMixin, ModelAdmin):
    media_csv_type = "media_assets"
    list_display = (
        "asset_code",
        "name",
        "folder",
        "provider",
        "resource_type",
        "upload_status",
        "verification_status",
        "is_active",
    )
    list_filter = ("provider", "resource_type", "upload_status", "verification_status", "is_active")
    search_fields = ("asset_code", "name", "public_id", "cloudinary_asset_id")


@admin.register(ProductMedia)
class ProductMediaAdmin(ActiveToggleMixin, MediaCSVAdminMixin, ModelAdmin):
    media_csv_type = "product_media"
    list_display = ("product", "media_asset", "media_role", "position", "is_primary", "is_active")
    list_filter = ("media_role", "is_primary", "is_active")
    search_fields = ("product__slug", "media_asset__asset_code")


@admin.register(VariantMedia)
class VariantMediaAdmin(ActiveToggleMixin, MediaCSVAdminMixin, ModelAdmin):
    media_csv_type = "variant_media"
    list_display = ("variant", "media_asset", "media_role", "position", "is_primary", "is_active")
    list_filter = ("media_role", "is_primary", "is_active")
    search_fields = ("variant__sku", "media_asset__asset_code")


@admin.register(CategoryMedia)
class CategoryMediaAdmin(ActiveToggleMixin, MediaCSVAdminMixin, ModelAdmin):
    media_csv_type = "category_media"
    list_display = ("category", "media_asset", "media_role", "position", "is_primary", "is_active")
    list_filter = ("media_role", "is_primary", "is_active")
    search_fields = ("category__slug", "media_asset__asset_code")


@admin.register(BrandMedia)
class BrandMediaAdmin(ActiveToggleMixin, MediaCSVAdminMixin, ModelAdmin):
    media_csv_type = "brand_media"
    list_display = ("brand", "media_asset", "media_role", "position", "is_primary", "is_active")
    list_filter = ("media_role", "is_primary", "is_active")
    search_fields = ("brand__slug", "media_asset__asset_code")


@admin.register(MediaTransformation)
class MediaTransformationAdmin(ActiveToggleMixin, MediaCSVAdminMixin, ModelAdmin):
    media_csv_type = "media_transformations"
    list_display = ("code", "name", "resource_type", "width", "height", "crop_mode", "is_active")
    list_filter = ("resource_type", "is_active")
    search_fields = ("code", "name")


@admin.register(MediaTag)
class MediaTagAdmin(ActiveToggleMixin, MediaCSVAdminMixin, ModelAdmin):
    media_csv_type = "media_tags"
    list_display = ("code", "name", "is_active")
    search_fields = ("code", "name")


@admin.register(MediaAssetTag)
class MediaAssetTagAdmin(MediaCSVAdminMixin, ModelAdmin):
    media_csv_type = "media_asset_tags"
    list_display = ("media_asset", "media_tag")
    search_fields = ("media_asset__asset_code", "media_tag__code")


@admin.register(MediaUploadHistory)
class MediaUploadHistoryAdmin(ModelAdmin):
    list_display = ("media_asset", "operation", "status", "new_public_id", "created_at")
    list_filter = ("operation", "status")
    search_fields = ("new_public_id", "previous_public_id")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False
