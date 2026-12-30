from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.conf import settings

from support.services import flag_sla_breaches, purge_old_ticket_files, purge_old_tickets


@shared_task
def check_support_sla_breaches() -> dict[str, int]:
    return flag_sla_breaches()


@shared_task
def purge_old_ticket_files_task() -> int:
    return purge_old_ticket_files(
        older_than=timedelta(days=settings.RETENTION_CUSTOMER_FILE_DAYS)
    )


@shared_task
def purge_old_tickets_task() -> int:
    return purge_old_tickets(older_than=timedelta(days=settings.RETENTION_SUPPORT_TICKET_DAYS))
