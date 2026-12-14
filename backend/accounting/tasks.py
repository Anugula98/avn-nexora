from __future__ import annotations

from typing import Any

from celery import shared_task

from accounting.services import build_export, mark_failed
from common.tasks import ReliableTask


class _ExportTask(ReliableTask):
    def on_failure(
        self, exc: Exception, task_id: str, args: Any, kwargs: dict[str, Any], einfo: Any
    ) -> None:
        mark_failed(args[0])
        super().on_failure(exc, task_id, args, kwargs, einfo)


@shared_task(base=_ExportTask)
def build_export_task(export_id: str) -> None:
    build_export(export_id)
