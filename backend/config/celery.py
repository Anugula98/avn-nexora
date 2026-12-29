import os
from typing import Any

from celery import Celery
from celery.signals import task_failure, task_postrun

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("avn_nexora")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@task_failure.connect
def _handle_task_failure(
    sender: Any = None,
    task_id: str = "",
    exception: Exception | None = None,
    args: tuple[Any, ...] = (),
    kwargs: dict[str, Any] | None = None,
    traceback: Any = None,
    **extra: Any,
) -> None:
    try:
        from common.tasks import record_dead_letter_task

        record_dead_letter_task(
            task_id=str(task_id or "unknown"),
            task_name=getattr(sender, "name", str(sender or "unknown")),
            args=args,
            kwargs=kwargs,
            exception=repr(exception),
            traceback_text=str(traceback or ""),
        )
    except Exception:  # noqa: S110
        pass


@task_postrun.connect
def _note_scheduled_job(task: Any = None, state: str | None = None, **extra: Any) -> None:
    """The admin list of jobs shows when each one ended, and whether it failed."""
    try:
        if task.request.is_eager or state not in ("SUCCESS", "FAILURE"):
            return
        from django.conf import settings
        from django.utils import timezone

        from common.models import ScheduledJob

        schedule = settings.CELERY_BEAT_SCHEDULE
        names = [name for name, entry in schedule.items() if entry["task"] == task.name]
        if names:
            ScheduledJob.objects.filter(name__in=names).update(
                last_finished_at=timezone.now(), last_failed=state == "FAILURE"
            )
    except Exception:  # noqa: S110
        pass
