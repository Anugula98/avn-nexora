from __future__ import annotations

from celery import shared_task

from quotations.services import expire_stale_quotes


@shared_task
def expire_stale_quotes_task() -> int:
    """Expire stale quotations past their validity timestamp."""
    return expire_stale_quotes()
