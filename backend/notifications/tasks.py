from __future__ import annotations

from typing import Any

from celery import shared_task

from notifications.reminders import send_reminders
from notifications.services import dispatch_notification, send_queued_email, unsent_email_ids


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


@shared_task
def send_queued_email_task(log_id: int) -> str:
    return send_queued_email(log_id)


@shared_task
def send_unsent_emails_task() -> int:
    """Send saved emails whose job was lost with Redis, or which the mail server refused."""
    return sum(send_queued_email(pk) == "sent" for pk in unsent_email_ids())


@shared_task
def send_reminder_emails_task() -> int:
    """Review requests, cart and quote reminders, and news of late deliveries."""
    return send_reminders()
