from __future__ import annotations

import logging
import time
from typing import Any

from celery import Task, shared_task
from django.conf import settings
from django.core.cache import cache

from common.models import DeadLetterTask

logger = logging.getLogger(__name__)

FILE_WORKER_SEEN = "alive:analysis-worker"
#: One check of a 3D file takes up to 90 seconds, so a few files in a row are no reason to worry.
FILE_WORKER_SILENT_SECONDS = 20 * 60
BACKUP_DONE = "backup:done"
#: Backups run every night, and before each deploy.
BACKUP_MISSING_SECONDS = 30 * 3600
#: Sentry creates the monitor from this with the first sign of life (PROD-009). Times in minutes.
ALIVE_MONITOR: Any = {
    "schedule": {"type": "interval", "value": 5, "unit": "minute"},
    "checkin_margin": 10,  # a deploy starts the scheduler again
    "failure_issue_threshold": 1,
    "recovery_threshold": 1,
}


def record_dead_letter_task(
    *,
    task_id: str,
    task_name: str,
    args: list[Any] | tuple[Any, ...] | None = None,
    kwargs: dict[str, Any] | None = None,
    exception: str,
    traceback_text: str = "",
) -> DeadLetterTask:
    return DeadLetterTask.objects.create(
        task_id=task_id,
        task_name=task_name,
        args_json=list(args or []),
        kwargs_json=dict(kwargs or {}),
        exception=exception,
        traceback_text=traceback_text,
    )


class ReliableTask(Task):
    """Base Celery task with exponential backoff retries and dead-letter persistence."""

    autoretry_for = (Exception,)
    retry_backoff = True
    retry_backoff_max = 300
    retry_jitter = True
    max_retries = 3
    acks_late = True

    def on_failure(
        self,
        exc: Exception,
        task_id: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        einfo: Any,
    ) -> None:
        record_dead_letter_task(
            task_id=str(task_id),
            task_name=self.name or "unknown",
            args=args,
            kwargs=kwargs,
            exception=repr(exc),
            traceback_text=str(getattr(einfo, "traceback", "") or ""),
        )
        super().on_failure(exc, task_id, args, kwargs, einfo)


@shared_task
def check_soft_link_orphans_task() -> int:
    """Daily integrity sweep over cross-app integer references (see common.integrity)."""
    from common.integrity import report_soft_link_orphans

    return report_soft_link_orphans()


@shared_task(ignore_result=True)
def file_worker_alive_task() -> None:
    """Runs on the 3D file worker, which has no way out to the internet."""
    cache.set(FILE_WORKER_SEEN, time.time(), timeout=None)


def _report_once_a_day(message: str) -> None:
    """Sentry mails about an error in the log; one every 5 minutes would use up its free plan."""
    if cache.add(f"reported:{message}", True, timeout=24 * 3600):
        logger.error(message)


@shared_task(ignore_result=True)
def report_alive_task() -> str:
    """Every 5 minutes: tells Sentry that the scheduler, the queue and both workers work.

    Sentry mails the owner when this stops, or when it says that the 3D file worker is silent.
    """
    now = time.time()
    seen = cache.get_or_set(FILE_WORKER_SEEN, now, timeout=None) or now
    status = "ok"
    if now - seen > FILE_WORKER_SILENT_SECONDS:
        status = "error"
        _report_once_a_day("The 3D file worker (analysis_worker) gives no sign of life")
    # A server without scripts/vps/backup.sh never noted one, so nothing is missing there.
    backup = cache.get(BACKUP_DONE)
    if backup is not None and now - backup > BACKUP_MISSING_SECONDS:
        _report_once_a_day("No backup has succeeded for more than 30 hours")
    if getattr(settings, "SENTRY_DSN", ""):
        from sentry_sdk.crons import capture_checkin

        capture_checkin(monitor_slug="workers", status=status, monitor_config=ALIVE_MONITOR)
    return status
