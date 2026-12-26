from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from common.admin_ops import ReadOnlyInlineMixin, StaffRBACMixin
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
    csv_match_field = "name"  # importing the starter file again updates the row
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
    list_display = ("name", "code", "note", "density_g_cm3", "is_active", "sort_order")
    list_filter = ("is_active", "supports_allowed")
    search_fields = ("name", "code")


@admin.register(PrintColor)
class PrintColorAdmin(CSVAdminMixin, ModelAdmin):
    csv_match_field = "name"  # importing the starter file again updates the row
    list_display = ("name", "hex_code", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name", "hex_code")


@admin.register(PrintLayerHeight)
class PrintLayerHeightAdmin(CSVAdminMixin, ModelAdmin):
    csv_match_field = "label"  # importing the starter file again updates the row
    list_display = ("label", "height_mm", "note", "is_active", "sort_order")
    list_filter = ("is_active",)


@admin.register(PrintInfillOption)
class PrintInfillOptionAdmin(CSVAdminMixin, ModelAdmin):
    csv_match_field = "label"  # importing the starter file again updates the row
    list_display = ("label", "percentage", "note", "is_active", "sort_order")
    list_filter = ("is_active",)


@admin.register(PrintFinishOption)
class PrintFinishOptionAdmin(CSVAdminMixin, ModelAdmin):
    csv_match_field = "name"  # importing the starter file again updates the row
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


class PersonalisedAssetInline(ReadOnlyInlineMixin, TabularInline):
    model = PersonalisedAsset
    extra = 0
    fields = ("role", "original_name", "mime_type", "size_bytes", "created_at")
    readonly_fields = fields


class DesignRevisionInline(ReadOnlyInlineMixin, TabularInline):
    model = DesignRevision
    extra = 0
    fields = ("revision_number", "action", "actor", "notes", "created_at")
    readonly_fields = fields


@admin.register(PersonalisedOrder)
class PersonalisedOrderAdmin(StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_quotation", "accounts.manage_manufacturing")
    list_display = ("order_number", "customer", "product_type", "status")
    list_filter = ("status", "product_type")
    search_fields = ("order_number", "customer__email")
    inlines = [PersonalisedAssetInline, DesignRevisionInline]
    actions = [*CSVAdminMixin.actions, "upload_preview_action", "start_production_action"]

    @admin.action(description="Upload staff design preview", permissions=["manage_quotation"])
    def upload_preview_action(
        self, request: HttpRequest, queryset: QuerySet[PersonalisedOrder]
    ) -> HttpResponse | None:
        from printing.services import upload_staff_design_preview

        selected = request.POST.getlist(ACTION_CHECKBOX_NAME)
        if len(selected) != 1 or queryset.count() > 1:
            messages.error(request, "Select a single personalised order to upload a preview.")
            return None
        order = (
            self.get_queryset(request)
            .select_related("customer", "product_type")
            .filter(pk=selected[0])
            .first()
        )
        if order is None:
            messages.error(request, "That personalised order no longer exists.")
            return None
        if request.POST.get("apply"):
            uploaded = request.FILES.get("preview_file")
            if uploaded is None:
                messages.error(request, "Please choose a preview file to upload.")
                return None
            notes = (request.POST.get("notes") or "").strip()
            try:
                upload_staff_design_preview(
                    order=order,
                    staff_user=request.user,
                    original_name=uploaded.name or "preview.png",
                    payload=uploaded.read(),
                    notes=notes,
                )
            except (ValidationError, Exception) as exc:
                messages.error(request, f"Order {order.order_number}: {exc}")
                return None
            messages.success(request, f"Order {order.order_number}: design preview uploaded.")
            return None
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "order": order,
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "title": f"Upload preview for {order.order_number}",
        }
        return TemplateResponse(request, "admin/printing/upload_preview.html", context)

    @admin.action(
        description="Start production for approved orders",
        permissions=["manage_manufacturing"],
    )
    def start_production_action(
        self, request: HttpRequest, queryset: QuerySet[PersonalisedOrder]
    ) -> None:
        from printing.services import start_personalised_production

        started = 0
        for order in queryset:
            try:
                start_personalised_production(order=order, staff_user=request.user)
                started += 1
            except Exception as exc:
                messages.error(request, f"Order {order.order_number}: {exc}")
        if started:
            messages.success(request, f"Started production for {started} personalised order(s).")


@admin.register(PersonalisedAsset)
class PersonalisedAssetAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("personalised_order", "role", "original_name", "mime_type", "size_bytes")
    list_filter = ("role",)
    search_fields = ("original_name", "personalised_order__order_number")


@admin.register(DesignRevision)
class DesignRevisionAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("personalised_order", "revision_number", "actor", "action")
    list_filter = ("action",)
