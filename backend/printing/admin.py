from django.contrib import admin
from unfold.admin import ModelAdmin

from common.admin_mixins import CSVAdminMixin
from printing.models import (
    DesignRevision,
    ModelConfiguration,
    ModelFile,
    PersonalisedAsset,
    PersonalisedOrder,
    PersonalisedProductType,
    PrintColor,
    PrintDeliveryOption,
    PrinterProfile,
    PrintFinishOption,
    PrintInfillOption,
    PrintingStorageSettings,
    PrintLayerHeight,
    PrintMaterial,
)


@admin.register(PrinterProfile)
class PrinterProfileAdmin(CSVAdminMixin, ModelAdmin):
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
class PrintingStorageSettingsAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "max_file_size_mb",
        "abandoned_upload_retention_hours",
        "completed_upload_retention_days",
        "signed_url_expiry_seconds",
        "updated_at",
    )


@admin.register(ModelFile)
class ModelFileAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("original_name", "format", "status", "size_bytes", "owner", "created_at")
    list_filter = ("format", "status", "manual_review_required")
    search_fields = ("original_name", "checksum_sha256", "storage_key")


@admin.register(PrintMaterial)
class PrintMaterialAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("name", "code", "supports_allowed", "is_active", "sort_order")
    list_filter = ("is_active", "supports_allowed")
    search_fields = ("name", "code")


@admin.register(PrintColor)
class PrintColorAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("name", "hex_code", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name", "hex_code")


@admin.register(PrintLayerHeight)
class PrintLayerHeightAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("label", "height_mm", "is_active", "sort_order")
    list_filter = ("is_active",)


@admin.register(PrintInfillOption)
class PrintInfillOptionAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("label", "percentage", "is_active", "sort_order")
    list_filter = ("is_active",)


@admin.register(PrintFinishOption)
class PrintFinishOptionAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("name", "is_active", "sort_order")
    list_filter = ("is_active",)


@admin.register(PrintDeliveryOption)
class PrintDeliveryOptionAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("name", "code", "estimated_days_label", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name", "code")


@admin.register(ModelConfiguration)
class ModelConfigurationAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("model_file", "material", "color", "layer_height", "infill", "finish")


@admin.register(PersonalisedProductType)
class PersonalisedProductTypeAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("code", "name", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("code", "name")


@admin.register(PersonalisedOrder)
class PersonalisedOrderAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("order_number", "customer", "product_type", "status")
    list_filter = ("status", "product_type")
    search_fields = ("order_number", "customer__email")


@admin.register(PersonalisedAsset)
class PersonalisedAssetAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("personalised_order", "role", "original_name", "mime_type", "size_bytes")
    list_filter = ("role",)
    search_fields = ("original_name", "personalised_order__order_number")


@admin.register(DesignRevision)
class DesignRevisionAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("personalised_order", "revision_number", "actor", "action")
    list_filter = ("action",)
