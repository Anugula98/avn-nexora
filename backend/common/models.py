from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from celery.schedules import crontab
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from common import scheduled_jobs

logger = logging.getLogger(__name__)


class FeatureFlag(models.Model):
    """Database-backed feature flag."""

    name = models.CharField(max_length=100, unique=True)
    enabled = models.BooleanField(default=False)
    description = models.CharField(max_length=255, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name}={'on' if self.enabled else 'off'}"


class DeadLetterTask(models.Model):
    """Dead-letter record for Celery tasks that exhausted retries or failed fatally."""

    task_id = models.CharField(max_length=128, db_index=True)
    task_name = models.CharField(max_length=255, db_index=True)
    args_json = models.JSONField(default=list, blank=True)
    kwargs_json = models.JSONField(default=dict, blank=True)
    exception = models.TextField()
    traceback_text = models.TextField(blank=True, default="")
    retried = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.task_name} ({self.task_id})"


class ScheduledJob(models.Model):
    """When a background job runs, as staff set it. The jobs come from CELERY_BEAT_SCHEDULE."""

    NORMAL, EVERY, DAILY, CRON = "normal", "every", "daily", "cron"
    TIMING_CHOICES = [
        (NORMAL, "Normal time"),
        (EVERY, "Every so many minutes"),
        (DAILY, "Once a day"),
        (CRON, "Cron (for experts)"),
    ]

    name = models.CharField(max_length=100, unique=True)
    enabled = models.BooleanField("switched on", default=True)
    timing = models.CharField("when", max_length=10, choices=TIMING_CHOICES, default=NORMAL)
    every_minutes = models.PositiveSmallIntegerField("minutes", null=True, blank=True)
    daily_at = models.TimeField(
        "time of day", null=True, blank=True, help_text="Indian time, such as 04:15."
    )
    cron = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Minute, hour, day, month and weekday (0 is Sunday), in Indian time. "
        "30 9 * * 1-5 means 9:30 from Monday to Friday. A day and a weekday must both match.",
    )
    changed_at = models.DateTimeField(default=timezone.now, editable=False)
    last_started_at = models.DateTimeField("last start", null=True, blank=True, editable=False)
    last_finished_at = models.DateTimeField("last end", null=True, blank=True, editable=False)
    last_failed = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return scheduled_jobs.info(self.name).title

    def _chosen(self) -> float | crontab:
        if self.timing == self.EVERY:
            if not self.every_minutes:
                raise ValidationError({"every_minutes": "Write a number of minutes, 1 or more."})
            return self.every_minutes * 60.0
        if self.timing == self.DAILY:
            if self.daily_at is None:
                raise ValidationError({"daily_at": "Choose a time."})
            return crontab(hour=self.daily_at.hour, minute=self.daily_at.minute)
        if self.timing == self.CRON:
            try:
                return scheduled_jobs.parse_cron(self.cron)
            except ValueError as exc:
                raise ValidationError({"cron": str(exc)}) from exc
        return scheduled_jobs.normal_schedule(self.name)

    def clean(self) -> None:
        job = scheduled_jobs.info(self.name)
        if not self.enabled and not job.optional:
            raise ValidationError({"enabled": "The shop needs this job, so it stays on."})
        chosen = self._chosen()
        if self.timing == self.NORMAL:
            return
        if scheduled_jobs.longest_wait(chosen) > job.longest:
            most = scheduled_jobs.in_words(job.longest * 60.0).lower()
            raise ValidationError(f"Too rare: this job must run at least {most}.")
        if scheduled_jobs.shortest_wait(chosen) < job.shortest:
            raise ValidationError(f"Too often: leave at least {job.shortest} minutes between runs.")

    def schedule(self) -> float | crontab:
        """The time in use. A saved time that is not valid any more gives the normal one."""
        try:
            self.clean()
            return self._chosen()
        except ValidationError:
            logger.warning("The saved time of %s is not valid; using the normal one", self.name)
            return scheduled_jobs.normal_schedule(self.name)

    def next_run(self) -> datetime | None:
        if not self.enabled:
            return None
        last = max(moment for moment in (self.changed_at, self.last_started_at) if moment)
        return scheduled_jobs.next_run(self.schedule(), last)

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.changed_at = timezone.now()  # the scheduler reads the row again
        super().save(*args, **kwargs)
