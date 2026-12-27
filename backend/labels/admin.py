import csv
import io

from django.contrib import admin
from django.http import HttpRequest
from unfold.admin import ModelAdmin, TabularInline

from common.admin_links import SoftLinkMixin
from common.admin_mixins import CSVAdminMixin
from labels import imports
from labels.models import (
    BarcodeIdentifier,
    LabelJob,
    LabelJobItem,
    LabelPrintEvent,
    LabelTemplate,
    LabelTemplateVersion,
)
from labels.services import LabelError


class VersionInline(TabularInline):
    model = LabelTemplateVersion
    extra = 0
    can_delete = False
    fields = ("version", "status", "published_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False


@admin.register(LabelTemplate)
class LabelTemplateAdmin(CSVAdminMixin, ModelAdmin):
    """Import, export and a sample file for templates: see ``labels/imports.py``.

    The starter file is ``backend/data/import/label_templates.csv``.
    """

    list_display = ("code", "name", "category", "width_mm", "height_mm", "is_system", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("code", "name")
    inlines = [VersionInline]
    csv_filename_prefix = "label_templates"

    def get_csv_columns(self) -> list[str]:
        return list(imports.COLUMNS)

    def get_csv_sample_row(self) -> list[str]:
        return [
            "price-tag-50x25",
            "Price tag",
            "mrp",
            "50",
            "25",
            "",
            '[{"id": "name", "type": "text", "x": 2, "y": 2, "w": 46, "h": 5, '
            '"text": "{{product_name}}", "font_size": 8}, {"id": "bc", "type": "barcode", '
            '"x": 2, "y": 9, "w": 46, "h": 12, "data": "{{barcode}}", "symbology": "code128"}]',
            "yes",
        ]

    def get_csv_row(self, obj: LabelTemplate) -> list[str]:
        return imports.export_template_row(obj)

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        done, errors = 0, []
        for line, row in enumerate(csv.DictReader(io.StringIO(csv_text)), start=2):
            try:
                imports.import_template_row(row, actor=request.user)
                done += 1
            except (LabelError, PermissionError) as exc:
                errors.append(f"Row {line} ({row.get('code') or 'no code'}): {exc}")
        return done, errors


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
class BarcodeIdentifierAdmin(SoftLinkMixin, ModelAdmin):
    list_display = ("value", "variant_id", "barcode_type", "is_primary", "is_active", "source")
    list_filter = ("barcode_type", "is_active", "source")
    search_fields = ("value",)

    def has_delete_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False
