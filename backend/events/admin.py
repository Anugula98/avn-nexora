from typing import Any

from django.contrib import admin
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from events.models import DomainEvent


@admin.register(DomainEvent)
class DomainEventAdmin(ModelAdmin):
    """View only: events are written by the services and processed by the publisher."""

    list_display = (
        "event_type",
        "aggregate_type",
        "aggregate_id",
        "occurred_at",
        "processed",
        "attempts",
        "last_error",
    )
    list_filter = ("processed", "event_type")
    search_fields = ("aggregate_id", "event_id")
    show_full_result_count = False

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
