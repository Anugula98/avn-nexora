from django.db import models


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
