from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.db import transaction
from django.db.models import QuerySet
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from common.admin_mixins import ActiveToggleMixin, CSVAdminMixin
from media_master.admin_forms import (
    MediaAssetForm,
    StandaloneMediaLinkForm,
    picture_preview,
)
from media_master.csv_io import import_media_csv_text
from media_master.models import (
    MediaAsset,
    MediaAssetTag,
    MediaFolder,
    MediaLink,
    MediaTag,
    MediaTransformation,
    MediaUploadHistory,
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


class SavePicturesMixin(ActiveToggleMixin):
    """Bulk changes save each picture, so the catalogue's copies of it follow."""

    actions = [*CSVAdminMixin.actions, "activate_selected", "deactivate_selected"]

    def set_active(self, queryset: QuerySet[Any], active: bool) -> int:
        with transaction.atomic():
            rows = list(queryset)
            for row in rows:
                row.is_active = active
                row.save()
        return len(rows)


@admin.register(MediaAsset)
class MediaAssetAdmin(SavePicturesMixin, MediaCSVAdminMixin, ModelAdmin):
    """The picture library."""

    media_csv_type = "media_assets"
    form = MediaAssetForm
    list_display = ("preview", "name", "used_in", "width", "height", "is_active")
    list_display_links = ("preview", "name")
    list_filter = ("is_active", "resource_type", "provider")
    search_fields = ("asset_code", "name", "alt_text", "public_id", "secure_url")
    readonly_fields = ("preview_large", "used_in", "width", "height", "original_filename")
    fields = (
        ("upload_image", "preview_large"),
        "name",
        "alt_text",
        "secure_url",
        "used_in",
        ("width", "height", "original_filename"),
        ("copyright_owner", "license_type"),
        ("asset_code", "is_active"),
    )

    def get_queryset(self, request: HttpRequest) -> QuerySet[MediaAsset]:
        return (
            super()
            .get_queryset(request)
            .prefetch_related(
                "links__product", "links__variant", "links__category", "links__brand"
            )
        )

    @admin.display(description="Preview")
    def preview(self, obj: MediaAsset) -> str:
        return picture_preview(obj.thumbnail or obj.secure_url)

    @admin.display(description="Current picture")
    def preview_large(self, obj: MediaAsset) -> str:
        return picture_preview(obj.medium or obj.secure_url, size=180)

    @admin.display(description="Used in")
    def used_in(self, obj: MediaAsset) -> str:
        links = list(obj.links.all()) if obj.pk else []
        shown = ", ".join(str(link) for link in links[:3])
        return f"{shown} (+{len(links) - 3})" if len(links) > 3 else shown or "Not used"


@admin.register(MediaLink)
class MediaLinkAdmin(SavePicturesMixin, CSVAdminMixin, ModelAdmin):
    """Every place a picture is used, filtered by type."""

    form = StandaloneMediaLinkForm
    list_display = ("preview", "media_type", "target_name", "is_primary", "position", "is_active")
    list_display_links = ("preview", "target_name")
    list_filter = ("media_type", "is_primary", "is_active")
    list_select_related = ("media_asset", "product", "variant", "category", "brand")
    search_fields = (
        "product__name", "variant__sku", "category__name", "brand__name",
        "media_asset__name", "alt_text",
    )
    autocomplete_fields = ("product", "variant", "category", "brand", "media_asset")
    readonly_fields = ("preview_large",)
    fields = (
        ("upload_image", "preview_large"),
        "media_asset",
        ("product", "variant"),
        ("category", "brand"),
        "site_slot",
        "alt_text",
        ("position", "is_primary", "is_active"),
    )

    def has_import_csv_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False  # "import_media_csv" handles links, one target type per file

    @admin.display(description="Preview")
    def preview(self, obj: MediaLink) -> str:
        return picture_preview(obj.thumb_url or obj.image_url)

    @admin.display(description="Current picture")
    def preview_large(self, obj: MediaLink) -> str:
        return picture_preview(obj.medium_url or obj.image_url, 180) if obj.media_asset_id else "—"

    @admin.display(description="Place")
    def target_name(self, obj: MediaLink) -> str:
        return obj.target_name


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
