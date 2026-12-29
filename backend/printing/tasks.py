from __future__ import annotations

from datetime import timedelta
from typing import Any

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings

from printing.services import (
    cleanup_abandoned_uploads,
    cleanup_expired_uploads,
    mark_analysis_failure,
    purge_old_personalised_pictures,
    run_model_analysis,
)
from printing.storage import StorageUnavailableError


@shared_task
def cleanup_abandoned_model_files() -> int:
    """Delete abandoned uploads, and finished uploads past the retention period."""
    return cleanup_abandoned_uploads() + cleanup_expired_uploads()


@shared_task
def purge_old_personalised_pictures_task() -> int:
    return purge_old_personalised_pictures(
        older_than=timedelta(days=settings.RETENTION_CUSTOMER_FILE_DAYS)
    )


@shared_task(
    bind=True,
    max_retries=5,
    queue="analysis",
    soft_time_limit=int(getattr(settings, "ANALYSIS_SOFT_TIME_LIMIT_SECONDS", 60)),
    time_limit=int(getattr(settings, "ANALYSIS_TIME_LIMIT_SECONDS", 90)),
)
def analyze_model_file(self: Any, model_file_id: str) -> str:
    """Scan and analyze an uploaded 3D model file in the isolated analysis queue."""
    try:
        return run_model_analysis(model_file_id)
    except StorageUnavailableError as exc:
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=60 * 2**self.request.retries) from exc
        mark_analysis_failure(
            model_file_id=model_file_id, error="File storage was unavailable for too long."
        )
        return "failed"
    except SoftTimeLimitExceeded:
        mark_analysis_failure(
            model_file_id=model_file_id,
            error="Model analysis exceeded time limit and was terminated.",
        )
        return "failed"
    except MemoryError:
        mark_analysis_failure(
            model_file_id=model_file_id,
            error="Model analysis exceeded memory limit and was terminated.",
        )
        return "failed"
