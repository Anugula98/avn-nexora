"""Customer emails for order events.

Called from the services that change orders. Each email is saved in NotificationLog together with
the order change (a rolled-back change emails nobody) and queued once that commits. A failure to
queue or send never breaks the order change: send_unsent_emails_task tries again later.
"""

from __future__ import annotations

import logging
from typing import Any

from django.db import transaction

from notifications.models import EmailTemplate, NotificationLog

logger = logging.getLogger(__name__)

# Order status -> email. "pending_payment" (order placed) is deliberately not emailed: unpaid
# checkouts are cancelled after 30 minutes, so the payment confirmation is the order confirmation.
STATUS_EVENTS = {
    "paid": EmailTemplate.EVENT_ORDER_PAID,
    "shipped": EmailTemplate.EVENT_ORDER_SHIPPED,
    "delivered": EmailTemplate.EVENT_ORDER_DELIVERED,
}


def notify_order(event_key: str, order: Any, **extra: Any) -> None:
    """Queue `event_key` for the order's customer once the current transaction commits."""
    recipient = str(getattr(order, "customer_email", "") or "").strip()
    if not recipient:
        return
    context = {
        "order_number": str(order.order_number),
        "total_inr": str(order.total_inr),
        **{key: str(value) for key, value in extra.items()},
    }
    log = NotificationLog.objects.create(
        event_key=event_key,
        recipient=recipient,
        status=NotificationLog.STATUS_QUEUED,
        context=context,
    )
    transaction.on_commit(lambda: _enqueue(log.pk))


def notify_order_status(order: Any, to_status: str) -> None:
    event_key = STATUS_EVENTS.get(to_status)
    if event_key is None:
        return
    extra: dict[str, Any] = {}
    if to_status == "shipped":
        from shipping.models import Shipment

        extra["awb_number"] = (
            Shipment.objects.filter(order_id=order.pk).values_list("awb_number", flat=True).first()
            or "to follow"
        )
    notify_order(event_key, order, **extra)


def _enqueue(log_id: int) -> None:
    from notifications.tasks import send_queued_email_task

    try:
        send_queued_email_task.delay(log_id)
    except Exception:  # noqa: BLE001 - email must never break the order flow
        logger.exception("Could not queue order email %s; it is sent later", log_id)
