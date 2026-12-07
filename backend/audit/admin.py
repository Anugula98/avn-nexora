from django.contrib import admin
from unfold.admin import ModelAdmin

from audit.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(ModelAdmin):
    list_display = ("action", "model_name", "object_id", "actor_email")
    list_filter = ("action", "model_name")
    search_fields = ("actor_email", "model_name", "object_id")
