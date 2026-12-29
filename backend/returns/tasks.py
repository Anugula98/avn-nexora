from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.conf import settings

from returns.services import purge_old_return_photos


@shared_task
def purge_old_return_photos_task() -> int:
    return purge_old_return_photos(
        older_than=timedelta(days=settings.RETENTION_CUSTOMER_FILE_DAYS)
    )
