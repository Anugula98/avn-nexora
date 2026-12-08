from django.contrib import admin
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from audit.models import AuditLog
from common.admin_mixins import CSVAdminMixin


@admin.register(AuditLog)
class AuditLogAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("action", "model_name", "object_id", "actor_email")
    list_filter = ("action", "model_name")
    search_fields = ("actor_email", "model_name", "object_id")
    actions = ["export_selected_csv", "export_selected_xlsx"]
    actions_list = ["export_all_csv_action", "export_all_xlsx_action"]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False
