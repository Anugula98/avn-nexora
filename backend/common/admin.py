from typing import Any

from django.contrib import admin, messages
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from common.admin_mixins import CSVAdminMixin
from common.flags import invalidate_flag_cache
from common.models import DeadLetterTask, FeatureFlag
from integrations.shipping import COURIERS, chosen_courier, courier_problem, server_courier


@admin.register(FeatureFlag)
class FeatureFlagAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("name", "enabled", "description", "updated_at")
    list_filter = ("enabled",)
    search_fields = ("name",)

    def save_model(self, request: HttpRequest, obj: FeatureFlag, form: Any, change: bool) -> None:
        super().save_model(request, obj, form, change)
        if obj.name.startswith("courier_"):
            self._explain_couriers(request)

    @staticmethod
    def _explain_couriers(request: HttpRequest) -> None:
        """Say which courier is used now: two flags and a server setting decide together."""
        names = [f"courier_{name}" for name in COURIERS]
        for name in names:
            invalidate_flag_cache(name)
        courier = chosen_courier()
        if server_courier():
            messages.warning(
                request,
                f"DELIVERY_PROVIDER={courier} on the server overrides the courier flags.",
            )
            return
        if courier:
            messages.info(request, f"New shipments now go with {courier.title()}.")
        if FeatureFlag.objects.filter(name__in=names, enabled=True).count() > 1:
            messages.warning(
                request,
                f"Both couriers are on, and {courier.title()} is used first. Turn it off to use "
                "the other one.",
            )
        if problem := courier_problem(courier):
            messages.warning(request, problem)


@admin.register(DeadLetterTask)
class DeadLetterTaskAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("task_id", "task_name")
    search_fields = ("task_id", "task_name")
