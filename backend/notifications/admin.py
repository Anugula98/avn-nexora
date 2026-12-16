from django.contrib import admin
from unfold.admin import ModelAdmin

from common.admin_mixins import CSVAdminMixin
from notifications.models import EmailTemplate, NotificationLog


@admin.register(EmailTemplate)
class EmailTemplateAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("event_key", "subject_template", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("event_key", "subject_template")


@admin.register(NotificationLog)
class NotificationLogAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("channel", "event_key", "recipient", "subject", "status", "attempts")
    list_filter = ("channel", "status", "event_key")
    search_fields = ("recipient", "subject", "event_key")
