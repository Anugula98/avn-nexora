from django.contrib import admin
from unfold.admin import ModelAdmin

from audit.models import AuditLog
from common.admin_mixins import CSVAdminMixin


@admin.register(AuditLog)
class AuditLogAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("action", "model_name", "object_id", "actor_email")
    list_filter = ("action", "model_name")
    search_fields = ("actor_email", "model_name", "object_id")
