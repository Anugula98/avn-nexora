from django.contrib import admin
from unfold.admin import ModelAdmin

from printing.models import (
    ModelFile,
    PrinterProfile,
    PrintingStorageSettings,
)


@admin.register(PrinterProfile)
class PrinterProfileAdmin(ModelAdmin):
    list_display = (
        "name",
        "build_volume_x_mm",
        "build_volume_y_mm",
        "build_volume_z_mm",
        "is_active",
        "updated_at",
    )
    list_filter = ("is_active",)


@admin.register(PrintingStorageSettings)
class PrintingStorageSettingsAdmin(ModelAdmin):
    list_display = (
        "max_file_size_mb",
        "abandoned_upload_retention_hours",
        "completed_upload_retention_days",
        "signed_url_expiry_seconds",
        "updated_at",
    )


@admin.register(ModelFile)
class ModelFileAdmin(ModelAdmin):
    list_display = ("original_name", "format", "status", "size_bytes", "owner", "created_at")
    list_filter = ("format", "status", "manual_review_required")
    search_fields = ("original_name", "checksum_sha256", "storage_key")
