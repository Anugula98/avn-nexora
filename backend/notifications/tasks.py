from __future__ import annotations

from typing import Any

from celery import shared_task

from notifications.services import dispatch_notification


# Retries a failed send (SMTP down) up to 3 times, backing off; each attempt is logged.
@shared_task(
    bind=True, autoretry_for=(Exception,), max_retries=3, retry_backoff=30, retry_jitter=True
)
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
