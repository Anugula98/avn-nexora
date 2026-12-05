from __future__ import annotations

from typing import Any

from celery import shared_task

from notifications.services import dispatch_notification


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_notification_task(
    self: object,
    event_key: str,
    recipient_email: str,
    context: dict[str, Any],
    recipient_phone: str = "",
) -> int:
    log = dispatch_notification(
        event_key=event_key,
        recipient_email=recipient_email,
        context=context,
        recipient_phone=recipient_phone,
    )
    return int(log.pk)
