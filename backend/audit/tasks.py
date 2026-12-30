from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.conf import settings

from audit.services import forget_old_internet_addresses


@shared_task
def forget_old_internet_addresses_task() -> int:
    return forget_old_internet_addresses(
        older_than=timedelta(days=settings.RETENTION_SECURITY_LOG_DAYS)
    )
