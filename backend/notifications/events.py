"""Emails that are saved with the change they report.

Called from the services that make the change. Each email is saved in NotificationLog together with
the change (a rolled-back change emails nobody) and queued once that commits. A failure to
queue or send never breaks the change: send_unsent_emails_task tries again later.
"""

from __future__ import annotations

import logging
import urllib.parse
from collections.abc import Iterable
from datetime import datetime, timedelta
from functools import partial
from typing import Any

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from notifications.models import EmailTemplate, NotificationLog
from notifications.services import DIRECT_EMAIL

logger = logging.getLogger(__name__)

# Order status -> email. "pending_payment" (order placed) is deliberately not emailed: unpaid
# checkouts are cancelled after 30 minutes, so the payment confirmation is the order confirmation.
STATUS_EVENTS = {
    "paid": EmailTemplate.EVENT_ORDER_PAID,
    "processing": EmailTemplate.EVENT_ORDER_PROCESSING,
    "shipped": EmailTemplate.EVENT_ORDER_SHIPPED,
    "delivered": EmailTemplate.EVENT_ORDER_DELIVERED,
    "cancelled": EmailTemplate.EVENT_ORDER_CANCELLED,
}
#: The reason with which payments.expire_unpaid_orders cancels an order.
UNPAID_EXPIRED = "Unpaid order expired"
#: The reason with which shipping prepares an order in the same moment as it ships it.
SHIPS_AT_ONCE = "Shipment preparing"


def order_link(order: Any) -> str:
    """Where the email's link opens the order.

    An account's order: its page under the customer's orders. A guest order: the tracking page,
    with the tracking code after "#": browsers never send that part to a server, so it stays out
    of server and proxy logs.
    """
    number = urllib.parse.quote(str(order.order_number))
    if getattr(order, "user_id", None):
        return f"{settings.FRONTEND_URL}/orders/{number}"
    token = urllib.parse.quote(str(getattr(order, "lookup_token", "") or ""))
    return f"{settings.FRONTEND_URL}/tracking?order={number}#code={token}"


def notify_order(event_key: str, order: Any, **extra: Any) -> None:
    """Queue `event_key` for the order's customer once the current transaction commits."""
    notify_customer(
        event_key,
        str(getattr(order, "customer_email", "") or ""),
        order_number=order.order_number,
        total_inr=order.total_inr,
        order_link=order_link(order),
        **extra,
    )


def notify_customer(event_key: str, recipient: str, **context: Any) -> None:
    """Queue `event_key` with these names filled in once the current transaction commits."""
    if not recipient.strip():
        return
    log = NotificationLog.objects.create(
        event_key=event_key,
        recipient=recipient.strip(),
        status=NotificationLog.STATUS_QUEUED,
        context={key: str(value) for key, value in context.items()},
    )
    transaction.on_commit(partial(_enqueue, log.pk))


def alert_shop(order: Any, event_key: str = EmailTemplate.EVENT_ORDER_ALERT, **extra: str) -> None:
    """Tell the shop about an order it has to do something for, by default a new one."""
    from checkout.sellers import order_alert_recipients

    path = reverse("admin:orders_order_change", args=[order.pk])
    for recipient in order_alert_recipients():
        notify_customer(
            event_key,
            recipient,
            order_number=order.order_number,
            total_inr=order.total_inr,
            customer_name=order.customer_name or "(no name)",
            customer_email=order.customer_email,
            admin_link=f"{settings.PUBLIC_API_ORIGIN or settings.FRONTEND_URL}{path}",
            **extra,
        )


def _parcel(order: Any) -> dict[str, str]:
    from shipping.models import Shipment

    shipment = Shipment.objects.filter(order_id=order.pk).first()
    courier = shipment.courier.strip() if shipment else ""
    return {
        "awb_number": (shipment.awb_number if shipment else "") or "to follow",
        "courier": f" ({courier})" if courier else "",
    }


def _refund_note(order: Any) -> str:
    """What a customer who cancelled hears about the money."""
    from payments.services import paid_by_bank, paid_order_ids

    if not paid_order_ids().filter(order_id=order.pk).exists():
        return "You were not charged."
    if paid_by_bank(order.pk):
        return f"We will pay ₹{order.total_inr} back by bank transfer."
    return f"We are refunding ₹{order.total_inr} to the payment method you used."


def notify_order_status(
    order: Any, to_status: str, *, from_status: str = "", reason: str = ""
) -> None:
    # Paid, or a company order on credit that starts without a payment.
    if from_status == "pending_payment" and to_status in ("paid", "processing"):
        alert_shop(order)
    event_key = STATUS_EVENTS.get(to_status)
    if event_key is None:
        return
    if to_status == "processing" and reason == SHIPS_AT_ONCE:
        return  # the shipped email follows in the same moment
    if to_status == "delivered" and from_status == "return_requested":
        return  # a refused return, not a delivery: returns.services tells the customer
    extra: dict[str, Any] = {}
    if to_status == "shipped":
        extra = _parcel(order)
    elif to_status == "cancelled":
        if reason == UNPAID_EXPIRED:
            event_key = EmailTemplate.EVENT_PAYMENT_EXPIRED
        else:
            extra["refund_note"] = _refund_note(order)
    notify_order(event_key, order, **extra)


def notify_out_for_delivery(order: Any, occurred_at: datetime) -> None:
    """Once a day at most, and only for news of today: couriers repeat and send updates late."""
    now = timezone.now()
    if order.status != "shipped" or timezone.localdate(occurred_at) != timezone.localdate(now):
        return
    today = NotificationLog.objects.filter(
        event_key=EmailTemplate.EVENT_OUT_FOR_DELIVERY,
        created_at__gte=now - timedelta(hours=12),
        context__order_number=order.order_number,
    )
    if not today.exists():
        notify_order(EmailTemplate.EVENT_OUT_FOR_DELIVERY, order, **_parcel(order))


def notify_failed_delivery(order: Any, occurred_at: datetime, note: str = "") -> None:
    """Tell the customer and the shop, once per attempt and only while it is still news."""
    now = timezone.now()
    if order.status != "shipped" or occurred_at < now - timedelta(hours=24):
        return
    told = NotificationLog.objects.filter(
        event_key__in=(
            EmailTemplate.EVENT_DELIVERY_FAILED,
            EmailTemplate.EVENT_DELIVERY_FAILED_ALERT,
        ),
        created_at__gte=now - timedelta(hours=12),
        context__order_number=order.order_number,
    )
    if told.exists():
        return
    address = getattr(order, "shipping_address", None)
    note = " ".join(note.split())
    words = {**_parcel(order), "courier_note": f"\nNote from the courier: {note}" if note else ""}
    notify_order(EmailTemplate.EVENT_DELIVERY_FAILED, order, **words)
    phone = address.phone if address else "(no number)"
    alert_shop(order, EmailTemplate.EVENT_DELIVERY_FAILED_ALERT, customer_phone=phone, **words)


def queue_email(*, recipients: Iterable[str], subject: str, body: str) -> None:
    """Queue an email with its own text, one per recipient, once the transaction commits."""
    for recipient in recipients:
        if not recipient.strip():
            continue
        log = NotificationLog.objects.create(
            event_key=DIRECT_EMAIL,
            recipient=recipient.strip(),
            subject=" ".join(subject.split())[:200],
            body=body,
            status=NotificationLog.STATUS_QUEUED,
            context={},  # not null: marks an email that is sent, and tried again, by the worker
        )
        transaction.on_commit(partial(_enqueue, log.pk))


def _enqueue(log_id: int) -> None:
    from notifications.tasks import send_queued_email_task

    try:
        send_queued_email_task.delay(log_id)
    except Exception:  # noqa: BLE001 - email must never break the order flow
        logger.exception("Could not queue email %s; it is sent later", log_id)
