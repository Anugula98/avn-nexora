from __future__ import annotations

from celery import shared_task

from support.services import flag_sla_breaches


@shared_task
def check_support_sla_breaches() -> dict[str, int]:
    return flag_sla_breaches()
