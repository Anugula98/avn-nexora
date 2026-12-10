from __future__ import annotations

from typing import Any

from celery import Task, shared_task

from common.models import DeadLetterTask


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
