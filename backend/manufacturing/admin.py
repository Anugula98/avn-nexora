from typing import Any

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, ReadOnlyInlineMixin, StaffRBACMixin
from manufacturing.models import (
    JobCostRecord,
    MaintenanceLog,
    PackingChecklist,
    Printer,
    PrintJob,
    PrintJobEvent,
    QCChecklistTemplate,
    QualityInspection,
    Spool,
)
from manufacturing.services import JOB_NEEDS_DECISION, close_job_of_cancelled_order
from orders.models import Order


class MaintenanceLogInline(TabularInline):
    model = MaintenanceLog
    extra = 0


@admin.register(Printer)
class PrinterAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("name", "model_name", "status", "next_maintenance_due_at", "is_active")
    list_filter = ("status", "is_active")
    search_fields = ("name", "model_name")
    inlines = [MaintenanceLogInline]


@admin.register(Spool)
class SpoolAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "spool_code",
        "material_code",
        "color_name",
        "remaining_weight_g",
        "supplier_name",
    )
    list_filter = ("material_code", "is_active")
    search_fields = ("spool_code", "material_code", "color_name", "supplier_name")


class PrintJobEventInline(ReadOnlyInlineMixin, TabularInline):
    model = PrintJobEvent
    extra = 0
    fields = ("created_at", "action", "from_status", "to_status", "actor", "notes")
    readonly_fields = fields


class QualityInspectionInline(ReadOnlyInlineMixin, TabularInline):
    model = QualityInspection
    extra = 0
    fields = readonly_fields = ("created_at", "passed", "inspector", "rework_triggered", "notes")


class OrderCancelledFilter(admin.SimpleListFilter):
    title = "order cancelled"
    parameter_name = "order_cancelled"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [("yes", "Already printing or made: staff to decide")]

    def queryset(self, request: HttpRequest, queryset: QuerySet[PrintJob]) -> QuerySet[PrintJob]:
        if self.value() != "yes":
            return queryset
        return queryset.filter(order__status=Order.STATUS_CANCELLED, status__in=JOB_NEEDS_DECISION)


@admin.register(PrintJob)
class PrintJobAdmin(StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_manufacturing",)
    list_display = (
        "job_number",
        "order",
        "source_type",
        "material_code",
        "priority",
        "status",
        "due_at",
    )
    list_filter = (OrderCancelledFilter, "source_type", "status", "priority")
    list_select_related = ("order",)
    search_fields = (
        "job_number",
        "order__order_number",
        "order__customer_email",
        "material_code",
        "color_name",
    )
    inlines = [QualityInspectionInline, PrintJobEventInline]
    actions = ["close_cancelled_action", "export_selected_csv", "export_selected_xlsx"]

    @admin.action(
        description="Stop print job (its order was cancelled)",
        permissions=["manage_manufacturing"],
    )
    def close_cancelled_action(self, request: HttpRequest, queryset: QuerySet[PrintJob]) -> None:
        for job in queryset:
            try:
                close_job_of_cancelled_order(job=job, actor=request.user)
            except ValidationError as exc:
                messages.error(request, f"{job.job_number}: {' '.join(exc.messages)}")
                continue
            messages.success(
                request,
                f"{job.job_number}: cancelled here. If the printer is still running, stop it "
                "at the machine.",
            )


@admin.register(QCChecklistTemplate)
class QCChecklistTemplateAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("name", "is_active")
    search_fields = ("name",)


class _JobRecordAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    """Written by the workshop steps of a print job; here only to look up, filter and export."""

    view_permissions = ("accounts.manage_manufacturing",)
    list_select_related = ("job",)
    search_fields = ("job__job_number", "job__order__order_number")


@admin.register(QualityInspection)
class QualityInspectionAdmin(_JobRecordAdmin):
    list_display = ("job", "passed", "rework_triggered", "inspector")
    list_filter = ("passed", "rework_triggered")


@admin.register(PackingChecklist)
class PackingChecklistAdmin(_JobRecordAdmin):
    list_display = ("job", "packed_by", "package_weight_grams", "dimensions_cm", "packed_at")


@admin.register(JobCostRecord)
class JobCostRecordAdmin(_JobRecordAdmin):
    list_display = (
        "job",
        "material_cost_inr",
        "machine_cost_inr",
        "labour_cost_inr",
        "total_actual_cost_inr",
    )
