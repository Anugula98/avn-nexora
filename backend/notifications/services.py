from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from common.services import is_enabled as is_flag_enabled
from integrations.sms import get_sms_provider
from notifications.models import EmailTemplate, NotificationLog

logger = logging.getLogger(__name__)

# An unsent email is tried again after 5, 10, 20... minutes (at most 4 hours) for two days.
RETRY_FIRST = timedelta(minutes=5)
RETRY_MAX = timedelta(hours=4)
RETRY_FOR = timedelta(days=2)

DEFAULT_TEMPLATES: dict[str, tuple[str, str]] = {
    EmailTemplate.EVENT_ORDER_PLACED: (
        "AVN Nexora Order {order_number} Placed",
        "Your order {order_number} for INR {total_inr} has been placed.",
    ),
    EmailTemplate.EVENT_ORDER_PAID: (
        "Payment Confirmed for Order {order_number}",
        "Payment received for order {order_number} (INR {total_inr}).\n\n"
        "See your order: {order_link}",
    ),
    EmailTemplate.EVENT_ORDER_SHIPPED: (
        "Order {order_number} Shipped",
        "Your order {order_number} has been shipped. AWB: {awb_number}.\n\nTrack it: {order_link}",
    ),
    EmailTemplate.EVENT_ORDER_DELIVERED: (
        "Order {order_number} Delivered",
        "Your order {order_number} has been delivered.\n\nSee your order: {order_link}",
    ),
    EmailTemplate.EVENT_RETURN_APPROVED: (
        "Return Approved for Order {order_number}",
        "Your return request for order {order_number} is approved. Return AWB: {return_awb}.",
    ),
    EmailTemplate.EVENT_REFUND_ISSUED: (
        "Refund Issued for Order {order_number}",
        "A refund of INR {refund_amount_inr} has been issued for order {order_number}.",
    ),
    EmailTemplate.EVENT_INVOICE_READY: (
        "Invoice Ready for Order {order_number}",
        "Your invoice {invoice_number} for order {order_number} is ready.",
    ),
}


#: ``event_key`` of an email whose text its sender wrote (events.queue_email): no template.
DIRECT_EMAIL = "direct"


def get_or_create_template(event_key: str) -> EmailTemplate:
    tpl = EmailTemplate.objects.filter(event_key=event_key).first()
    if tpl is not None:
        return tpl
    subj, body = DEFAULT_TEMPLATES.get(
        event_key,
        (f"AVN Nexora Notification ({event_key})", "Notification for {order_number}."),
    )
    # Not a plain create: two first emails of a kind at once must not collide.
    tpl, _ = EmailTemplate.objects.get_or_create(
        event_key=event_key,
        defaults={"subject_template": subj, "body_template": body, "is_active": True},
    )
    return tpl


def _signature() -> str:
    """Who sent the email and how to reach them, from the seller details."""
    from checkout.sellers import public_company

    company = public_company()
    reach = " | ".join(value for value in (company["email"], company["phone"]) if value)
    return f"\n\n{company['company_name']}\n{reach}" if reach else ""


def dispatch_notification(
    *,
    event_key: str,
    recipient_email: str,
    context: dict[str, Any],
    recipient_phone: str = "",
) -> NotificationLog:
    """Render admin-editable template, send email (and optional SMS), and log."""
    tpl = get_or_create_template(event_key)
    safe_ctx = {k: str(v) for k, v in context.items()}
    safe_ctx.setdefault("order_link", f"{settings.FRONTEND_URL}/tracking")
    subject = tpl.subject_template.format_map({**{k: "" for k in safe_ctx}, **safe_ctx})
    body = tpl.body_template.format_map({**{k: "" for k in safe_ctx}, **safe_ctx})

    if not tpl.is_active:
        return NotificationLog.objects.create(
            channel=NotificationLog.CHANNEL_EMAIL,
            event_key=event_key,
            recipient=recipient_email,
            subject=subject,
            body=body,
            status=NotificationLog.STATUS_SKIPPED,
        )

    try:
        send_mail(
            subject=subject,
            message=body + _signature(),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient_email],
            fail_silently=False,
        )
        log = NotificationLog.objects.create(
            channel=NotificationLog.CHANNEL_EMAIL,
            event_key=event_key,
            recipient=recipient_email,
            subject=subject,
            body=body,
            status=NotificationLog.STATUS_SENT,
        )
    except Exception as exc:
        log = NotificationLog.objects.create(
            channel=NotificationLog.CHANNEL_EMAIL,
            event_key=event_key,
            recipient=recipient_email,
            subject=subject,
            body=body,
            status=NotificationLog.STATUS_FAILED,
            error_message=str(exc)[:255],
        )
        raise

    if recipient_phone and is_flag_enabled("sms_notifications"):
        get_sms_provider().send_sms(recipient_phone, body)
        NotificationLog.objects.create(
            channel=NotificationLog.CHANNEL_SMS,
            event_key=event_key,
            recipient=recipient_phone,
            body=body,
            status=NotificationLog.STATUS_SENT,
        )

    return log


def send_queued_email(log_id: int) -> str:
    """Send a saved email once; returns its new status. Failures are saved, not raised."""
    with transaction.atomic():
        log = (
            NotificationLog.objects.select_for_update(skip_locked=True)
            .filter(
                pk=log_id,
                context__isnull=False,
                status__in=(NotificationLog.STATUS_QUEUED, NotificationLog.STATUS_FAILED),
            )
            .first()
        )
        if log is None:  # sent already, or being sent right now
            return ""
        direct = log.event_key == DIRECT_EMAIL
        tpl = None if direct else get_or_create_template(log.event_key)
        context = {key: str(value) for key, value in (log.context or {}).items()}
        # Emails saved before the link existed still have a place to point to.
        context.setdefault("order_link", f"{settings.FRONTEND_URL}/tracking")
        log.attempts += 1
        log.last_attempt_at = timezone.now()
        log.error_message = ""
        try:
            if tpl is not None:
                log.subject = tpl.subject_template.format_map(context)[:200]
                log.body = tpl.body_template.format_map(context)
            if tpl is None or tpl.is_active:
                send_mail(
                    subject=log.subject,
                    message=log.body + (_signature() if tpl is not None else ""),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[log.recipient],
                    fail_silently=False,
                )
                log.status = NotificationLog.STATUS_SENT
            else:
                log.status = NotificationLog.STATUS_SKIPPED
        except Exception as exc:  # noqa: BLE001 - saved and tried again later
            logger.warning("Email %s could not be sent", log.pk, exc_info=True)
            log.status = NotificationLog.STATUS_FAILED
            log.error_message = str(exc)[:255]
        log.save()
    return log.status


def unsent_email_ids(limit: int = 200) -> list[int]:
    """Saved emails that should have been sent by now."""
    now = timezone.now()
    due = []
    rows = NotificationLog.objects.filter(
        context__isnull=False,
        status__in=(NotificationLog.STATUS_QUEUED, NotificationLog.STATUS_FAILED),
        created_at__gte=now - RETRY_FOR,
        created_at__lte=now - RETRY_FIRST,
    ).order_by("created_at")
    for log in rows.iterator():
        wait = min(RETRY_FIRST * 2**log.attempts, RETRY_MAX)
        if (log.last_attempt_at or log.created_at) <= now - wait:
            due.append(log.pk)
        if len(due) >= limit:
            break
    return due
