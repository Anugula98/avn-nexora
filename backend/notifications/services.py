from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.mail import send_mail

from common.services import is_enabled as is_flag_enabled
from integrations.sms import get_sms_provider
from notifications.models import EmailTemplate, NotificationLog

DEFAULT_TEMPLATES: dict[str, tuple[str, str]] = {
    EmailTemplate.EVENT_ORDER_PLACED: (
        "AVN Nexora Order {order_number} Placed",
        "Your order {order_number} for INR {total_inr} has been placed.",
    ),
    EmailTemplate.EVENT_ORDER_PAID: (
        "Payment Confirmed for Order {order_number}",
        "Payment received for order {order_number} (INR {total_inr}).",
    ),
    EmailTemplate.EVENT_ORDER_SHIPPED: (
        "Order {order_number} Shipped",
        "Your order {order_number} has been shipped. AWB: {awb_number}.",
    ),
    EmailTemplate.EVENT_ORDER_DELIVERED: (
        "Order {order_number} Delivered",
        "Your order {order_number} has been delivered.",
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
        "GST Invoice Ready for Order {order_number}",
        "Your GST invoice {invoice_number} for order {order_number} is ready.",
    ),
}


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
            message=body,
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
