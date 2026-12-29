from datetime import datetime
from typing import Any

from django.contrib import admin, messages
from django.http import HttpRequest
from django.utils import timezone
from unfold.admin import ModelAdmin

from common import scheduled_jobs
from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin
from common.flags import invalidate_flag_cache
from common.models import DeadLetterTask, FeatureFlag, ScheduledJob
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


@admin.register(ScheduledJob)
class ScheduledJobAdmin(LockedRecordsMixin, ModelAdmin):
    """The jobs come from the code: staff change when they run, not which ones exist."""

    editable_fields = ("enabled", "timing", "every_minutes", "daily_at", "cron")
    list_display = ("job", "purpose", "runs", "last_start", "result", "next_start")
    list_filter = ("enabled", "last_failed")
    search_fields = ("name",)
    list_per_page = 50
    conditional_fields = {
        "every_minutes": "timing == 'every'",
        "daily_at": "timing == 'daily'",
        "cron": "timing == 'cron'",
    }
    fieldsets = (
        (None, {"fields": ("job", "purpose", "runs", "normal", "limits")}),
        ("Change the time", {"fields": editable_fields}),
        ("Runs", {"fields": ("last_start", "last_end", "result", "next_start")}),
    )

    def get_readonly_fields(self, request: HttpRequest | None, obj: Any = None) -> list[str]:
        shown = ["job", "purpose", "runs", "normal", "limits"]
        shown += ["last_start", "last_end", "result", "next_start"]
        fixed = obj is not None and scheduled_jobs.info(obj.name).fixed
        return [*shown, *(self.editable_fields if fixed else ())]

    def get_search_results(
        self, request: HttpRequest, queryset: Any, search_term: str
    ) -> tuple[Any, bool]:
        """Also by the words staff see, which are not in the table."""
        found, distinct = super().get_search_results(request, queryset, search_term)
        words = search_term.lower().split()
        names = [
            name
            for name, job in scheduled_jobs.JOBS.items()
            if words and all(word in f"{job.title} {job.purpose}".lower() for word in words)
        ]
        return found | queryset.filter(name__in=names), distinct

    def save_model(self, request: HttpRequest, obj: ScheduledJob, form: Any, change: bool) -> None:
        if not form.changed_data:
            return  # saving would start the wait of the job again
        super().save_model(request, obj, form, change)
        messages.info(request, "The scheduler takes this over within a minute.")

    @admin.display(description="Job", ordering="name")
    def job(self, obj: ScheduledJob) -> str:
        return str(obj)

    @admin.display(description="What it does")
    def purpose(self, obj: ScheduledJob) -> str:
        return scheduled_jobs.info(obj.name).purpose

    @admin.display(description="Runs")
    def runs(self, obj: ScheduledJob) -> str:
        return scheduled_jobs.in_words(obj.schedule()) if obj.enabled else "Switched off"

    @admin.display(description="Normal time")
    def normal(self, obj: ScheduledJob) -> str:
        return scheduled_jobs.in_words(scheduled_jobs.normal_schedule(obj.name))

    @admin.display(description="Limits")
    def limits(self, obj: ScheduledJob) -> str:
        job = scheduled_jobs.info(obj.name)
        if job.fixed:
            return "The alert about a stopped worker needs this time, so it cannot be changed."
        most = scheduled_jobs.in_words(job.longest * 60.0).lower()
        return f"At least {most}. " + (
            "You can switch it off." if job.optional else "The shop needs it, so it stays on."
        )

    @staticmethod
    def _moment(moment: datetime | None) -> str:
        return f"{timezone.localtime(moment):%d %b %Y, %H:%M}" if moment else "Not yet"

    @admin.display(description="Last start", ordering="last_started_at")
    def last_start(self, obj: ScheduledJob) -> str:
        return self._moment(obj.last_started_at)

    @admin.display(description="Last end")
    def last_end(self, obj: ScheduledJob) -> str:
        return self._moment(obj.last_finished_at)

    @admin.display(description="Result", ordering="last_failed")
    def result(self, obj: ScheduledJob) -> str:
        if obj.last_finished_at is None:
            return "Not yet"
        return "Failed" if obj.last_failed else "OK"

    @admin.display(description="Next start")
    def next_start(self, obj: ScheduledJob) -> str:
        moment = obj.next_run()
        if moment is None:
            return "Switched off"
        return "Now" if moment <= timezone.now() else self._moment(moment)
