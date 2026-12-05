from __future__ import annotations

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings

from printing.services import cleanup_abandoned_uploads, mark_analysis_failure, run_model_analysis


@shared_task
def cleanup_abandoned_model_files() -> int:
    """Clean up abandoned pending model file uploads past retention."""
    return cleanup_abandoned_uploads()


@shared_task(
    queue="analysis",
    soft_time_limit=int(getattr(settings, "ANALYSIS_SOFT_TIME_LIMIT_SECONDS", 60)),
    time_limit=int(getattr(settings, "ANALYSIS_TIME_LIMIT_SECONDS", 90)),
)
def analyze_model_file(model_file_id: str) -> str:
    """Scan and analyze an uploaded 3D model file in the isolated analysis queue."""
    try:
        return run_model_analysis(model_file_id)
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
