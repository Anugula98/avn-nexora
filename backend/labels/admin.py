from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from labels.models import (
    BarcodeIdentifier,
    LabelJob,
    LabelJobItem,
    LabelPrintEvent,
    LabelTemplate,
    LabelTemplateVersion,
)


class VersionInline(TabularInline):
    model = LabelTemplateVersion
    extra = 0
    can_delete = False
    fields = ("version", "status", "published_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False


@admin.register(LabelTemplate)
class LabelTemplateAdmin(ModelAdmin):
    list_display = ("code", "name", "category", "width_mm", "height_mm", "is_system", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("code", "name")
    inlines = [VersionInline]


class ItemInline(TabularInline):
    model = LabelJobItem
    extra = 0
    can_delete = False
    readonly_fields = ("variant_id", "copies", "data_snapshot")

    def has_add_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False


class EventInline(TabularInline):
    model = LabelPrintEvent
    extra = 0
    can_delete = False
    readonly_fields = ("action", "copies_total", "reason", "performed_by", "created_at")

    def has_add_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False


@admin.register(LabelJob)
class LabelJobAdmin(ModelAdmin):
    list_display = ("job_number", "template_version", "status", "created_by", "created_at")
    list_filter = ("status",)
    search_fields = ("job_number",)
    readonly_fields = (
        "job_number",
        "template_version",
        "status",
        "declarations",
        "warnings",
        "idempotency_key",
        "created_by",
    )
    inlines = [ItemInline, EventInline]

    def has_add_permission(self, request) -> bool:  # type: ignore[no-untyped-def]
        return False

    def has_delete_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False


@admin.register(BarcodeIdentifier)
class BarcodeIdentifierAdmin(ModelAdmin):
    list_display = ("value", "variant_id", "barcode_type", "is_primary", "is_active", "source")
    list_filter = ("barcode_type", "is_active", "source")
    search_fields = ("value",)

    def has_delete_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False
