from django.contrib import admin
from unfold.admin import ModelAdmin

from labelprint.models import LabelPrinter, PrintAgent, PrintTask


@admin.register(PrintAgent)
class PrintAgentAdmin(ModelAdmin):
    list_display = ("name", "status", "agent_version", "last_seen_at")
    list_filter = ("status",)
    readonly_fields = (
        "status",
        "public_key",
        "enrolment_code_hash",
        "enrolment_expires_at",
        "agent_version",
        "last_seen_at",
        "revoked_at",
        "created_by",
    )

    def has_delete_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False


@admin.register(LabelPrinter)
class LabelPrinterAdmin(ModelAdmin):
    list_display = ("code", "name", "windows_queue", "dpi", "media_width_mm", "agent", "is_active")


@admin.register(PrintTask)
class PrintTaskAdmin(ModelAdmin):
    list_display = ("id", "label_job_id", "printer", "status", "created_at", "sent_at")
    list_filter = ("status", "printer")
    readonly_fields = [f.name for f in PrintTask._meta.fields]

    def has_add_permission(self, request) -> bool:  # type: ignore[no-untyped-def]
        return False

    def has_delete_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False
