from django.contrib import admin
from unfold.admin import ModelAdmin

from common.models import DeadLetterTask, FeatureFlag


@admin.register(FeatureFlag)
class FeatureFlagAdmin(ModelAdmin):
    list_display = ("name", "enabled", "updated_at")
    list_filter = ("enabled",)
    search_fields = ("name",)


@admin.register(DeadLetterTask)
class DeadLetterTaskAdmin(ModelAdmin):
    list_display = ("task_id", "task_name")
    search_fields = ("task_id", "task_name")
