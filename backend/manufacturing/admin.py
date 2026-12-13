from typing import Any

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from common.admin_ops import StaffRBACMixin
from manufacturing.models import MaintenanceLog, Printer, PrintJob, Spool
from manufacturing.services import JOB_NEEDS_DECISION, close_job_of_cancelled_order
from orders.models import Order


class MaintenanceLogInline(TabularInline):
    model = MaintenanceLog
    extra = 0


@admin.register(Printer)
class PrinterAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("name", "model_name", "status", "next_maintenance_due_at", "is_active")
    list_filter = ("status", "is_active")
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
