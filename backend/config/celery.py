import os
from typing import Any

from celery import Celery
from celery.signals import task_failure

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
