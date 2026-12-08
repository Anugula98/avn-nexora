from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from manufacturing.models import MaintenanceLog, Printer, PrintJob, Spool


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


@admin.register(PrintJob)
class PrintJobAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("job_number", "source_type", "material_code", "priority", "status", "due_at")
    list_filter = ("source_type", "status", "priority")
