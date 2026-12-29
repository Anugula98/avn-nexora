from __future__ import annotations

import logging
import string
from datetime import timedelta
from email.utils import formataddr, parseaddr
from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils import timezone

from common.services import is_enabled as is_flag_enabled
from integrations.sms import get_sms_provider
from notifications.design import TO_THE_SHOP, html_email, order_facts
from notifications.models import EmailTemplate, NotificationLog

logger = logging.getLogger(__name__)

# An unsent email is tried again after 5, 10, 20... minutes (at most 4 hours) for two days.
RETRY_FIRST = timedelta(minutes=5)
RETRY_MAX = timedelta(hours=4)
RETRY_FOR = timedelta(days=2)

#: The words of each email. A line "Words: {order_link}" becomes a button in the designed email.
DEFAULT_TEMPLATES: dict[str, tuple[str, str]] = {
    EmailTemplate.EVENT_ORDER_PLACED: (
        "We have your order {order_number}",
        "Your order for ₹{total_inr} is placed. We start on it as soon as it is paid.\n\n"
        "See your order: {order_link}",
    ),
    EmailTemplate.EVENT_ORDER_PAID: (
        "Order confirmed: {order_number}",
        "We have received your payment of ₹{total_inr} and your order is confirmed. "
        "We will email you again when it ships.\n\nSee your order: {order_link}",
    ),
    EmailTemplate.EVENT_ORDER_PROCESSING: (
        "We are preparing your order {order_number}",
        "Your order is being prepared. The next email has the tracking number.\n\n"
        "See your order: {order_link}",
    ),
    EmailTemplate.EVENT_ORDER_SHIPPED: (
        "Shipped: your order {order_number}",
        "Your order is with the courier{courier}.\nTracking number (AWB): {awb_number}\n\n"
        "Track your order: {order_link}",
    ),
    EmailTemplate.EVENT_OUT_FOR_DELIVERY: (
        "Arriving today: your order {order_number}",
        "The courier is bringing your order today. Please keep your phone at hand.\n"
        "Tracking number (AWB): {awb_number}\n\nTrack your order: {order_link}",
    ),
    EmailTemplate.EVENT_ORDER_DELIVERED: (
        "Delivered: your order {order_number}",
        "The courier has delivered your order. If anything is missing or damaged, reply to this "
        "email with a photo.\n\nSee your order: {order_link}",
    ),
    EmailTemplate.EVENT_ORDER_CANCELLED: (
        "Cancelled: your order {order_number}",
        "Your order is cancelled. {refund_note}\n\nSee your order: {order_link}",
    ),
    EmailTemplate.EVENT_PAYMENT_EXPIRED: (
        "Payment not completed for order {order_number}",
        "We did not receive the payment for this order in time, so we have cancelled it. If money "
        "did leave your account, it is refunded.\n\nStill want it? Order again in the shop.\n\n"
        "Go to the shop: {shop_link}",
    ),
    EmailTemplate.EVENT_RETURN_REQUESTED: (
        "Return request received for order {order_number}",
        "We have your return request and will check it. We will email you when it is decided. "
        "Please keep the product and its packing until then.\n\nSee your order: {order_link}",
    ),
    EmailTemplate.EVENT_RETURN_APPROVED: (
        "Return approved for order {order_number}",
        "Your return is approved and the courier will collect it. Please pack the product in its "
        "original box.\nReturn tracking number (AWB): {return_awb}\n\n"
        "See your order: {order_link}",
    ),
    EmailTemplate.EVENT_RETURN_REJECTED: (
        "About your return for order {order_number}",
        "We have inspected the product you sent back and cannot accept this return. Reply to this "
        "email if you want to know more or do not agree.\n\nSee your order: {order_link}",
    ),
    EmailTemplate.EVENT_REFUND_ISSUED: (
        "Refund of ₹{refund_amount_inr} for order {order_number}",
        "We have refunded ₹{refund_amount_inr} to the payment method you used. Your bank decides "
        "how soon it shows on your statement.\n\nSee your order: {order_link}",
    ),
    EmailTemplate.EVENT_INVOICE_READY: (
        "Invoice {invoice_number} for order {order_number}",
        "Your invoice {invoice_number} is attached to this email as a PDF.\n\n"
        "See your order: {order_link}",
    ),
    EmailTemplate.EVENT_DELIVERY_DELAYED: (
        "Your order {order_number} is running late",
        "We are sorry: your order should have reached you by {expected_date} and is taking longer. "
        "You do not have to do anything. Reply to this email if you need it by a certain day.\n\n"
        "Track your order: {order_link}",
    ),
    EmailTemplate.EVENT_REVIEW_REQUEST: (
        "How is your order from {shop_name}?",
        "You have had your order for a few days now. Would you tell other customers how it is? "
        "A sentence or two helps them choose.\n\n{review_links}\n\n"
        "Is something wrong with it? Reply to this email and we will help.",
    ),
    EmailTemplate.EVENT_CART_REMINDER: (
        "You left something in your cart",
        "These are still in your cart:\n\n{cart_items}\n\n"
        "We cannot keep them aside, so they may sell out.\n\nGo to your cart: {cart_link}",
    ),
    EmailTemplate.EVENT_QUOTE_EXPIRING: (
        "Your quote {quote_number} ends soon",
        "Your custom print quote {quote_number} for ₹{total_inr} is valid until {valid_until}. "
        "After that we have to work out the price again.\n\nSee your quote: {quote_link}",
    ),
    EmailTemplate.EVENT_WELCOME: (
        "Welcome to {shop_name}",
        "Your email address is confirmed and your account is ready. You can follow your orders, "
        "save products for later and ask for a quote for your own 3D model.\n\n"
        "Go to the shop: {shop_link}",
    ),
    EmailTemplate.EVENT_ORDER_ALERT: (
        "New order {order_number}: ₹{total_inr}",
        "Customer: {customer_name}\nEmail: {customer_email}\n\nOpen the order: {admin_link}",
    ),
    EmailTemplate.EVENT_DELIVERY_FAILED: (
        "The courier could not deliver your order {order_number}",
        "The courier tried to deliver your order and could not.{courier_note}\n\n"
        "Please check the address below. Is it wrong, or have you changed your phone number? "
        "Reply to this email today, so that we can tell the courier before the next attempt.\n"
        "Tracking number (AWB): {awb_number}\n\nTrack your order: {order_link}",
    ),
    EmailTemplate.EVENT_DELIVERY_FAILED_ALERT: (
        "Delivery failed: order {order_number}",
        "The courier{courier} could not deliver this order.{courier_note}\n"
        "Tracking number (AWB): {awb_number}\n\n"
        "Customer: {customer_name}\nPhone: {customer_phone}\nEmail: {customer_email}\n\n"
        "Call the customer, check the address and the phone number, and tell the courier. After "
        "a few failed attempts the parcel comes back to you.\n\nOpen the order: {admin_link}",
    ),
}
#: For the preview in Django admin, and the names a template may use.
SAMPLE_CONTEXT = {
    "order_number": "AVN-20261228-SAMPLE",
    "total_inr": "748.00",
    "order_link": "https://example.com/orders/AVN-20261228-SAMPLE",
    "shop_link": "https://example.com/shop",
    "awb_number": "1234567890",
    "courier": " (Delhivery)",
    "refund_note": "We are refunding ₹748.00 to the payment method you used.",
    "return_awb": "9876543210",
    "refund_amount_inr": "748.00",
    "invoice_number": "INV/26-27/000000",
    "shop_name": "AVN Nexora",
    "customer_name": "Asha",
    "customer_email": "asha@example.com",
    "expected_date": "24 December 2026",
    "review_links": "Review PLA+ Filament: https://example.com/products/pla#reviews",
    "cart_items": "1 x PLA+ Filament, Jet Black",
    "cart_link": "https://example.com/cart",
    "quote_number": "Q-20261228-SAMPLE",
    "valid_until": "30 December 2026, 18:00",
    "quote_link": "https://example.com/quotes",
    "admin_link": "https://example.com/admin",
    "courier_note": "\nNote from the courier: Customer not available",
    "customer_phone": "+91 90000 00000",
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

    company = public_company("emails")
    name = company["company_name"]
    if company["legal_name"]:
        name = f"{name} ({company['legal_name']})"
    reach = " | ".join(value for value in (company["email"], company["phone"]) if value)
    return f"\n\n{name}\n{reach}" if reach else ""


def _public(text: str) -> str:
    """An email text as saved by staff, without the legal name unless emails may show it."""
    from checkout.sellers import current_seller, hide_legal_name

    return hide_legal_name(text, current_seller(), "emails")


def _shop_name() -> str:
    from checkout.sellers import public_company

    return " ".join(public_company()["company_name"].split())


class _Context(dict[str, str]):
    """An email saved by an older version may lack a name that the words use now."""

    def __missing__(self, key: str) -> str:
        return ""


def _context(values: dict[str, Any]) -> _Context:
    context = _Context({key: str(value) for key, value in values.items()})
    # Emails saved before the link existed still have a place to point to.
    context.setdefault("order_link", f"{settings.FRONTEND_URL}/tracking")
    context.setdefault("shop_link", f"{settings.FRONTEND_URL}/shop")
    context.setdefault("shop_name", _shop_name())
    return context


def template_problem(text: str) -> str:
    """Why an email with these words could not be sent; "" when they are fine."""
    try:
        names = [name for _, name, _, _ in string.Formatter().parse(text) if name is not None]
    except ValueError:
        return "A curly bracket is not closed or not opened. Write names like {order_number}."
    unknown = sorted({name for name in names if name not in SAMPLE_CONTEXT})
    if unknown:
        return f"Unknown name: {', '.join('{' + name + '}' for name in unknown)}."
    return ""


def sender() -> str:
    """The shop's name with its address, so that inboxes show "AVN Nexora" and not "info"."""
    name, address = parseaddr(settings.DEFAULT_FROM_EMAIL)
    return formataddr((name or _shop_name(), address))


def send_email(
    *,
    recipient: str,
    subject: str,
    message: str,
    html: str = "",
    attachments: list[tuple[str, bytes, str]] | None = None,
    reply_to: str = "",
    unsubscribe: str = "",
) -> None:
    """Send one email as plain text and, when given, as a designed page. Raises when it fails."""
    from checkout.sellers import public_company

    answers_to = reply_to or public_company()["email"].strip()
    email = EmailMultiAlternatives(
        subject=subject,
        body=message,
        from_email=sender(),
        to=[recipient],
        reply_to=[answers_to] if answers_to else None,
        # Mail programs show their own unsubscribe button with these two (RFC 8058).
        headers={
            "List-Unsubscribe": f"<{unsubscribe}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        }
        if unsubscribe
        else None,
    )
    if html:
        email.attach_alternative(html, "text/html")
    for name, content, content_type in attachments or []:
        email.attach(name, content, content_type)
    email.send(fail_silently=False)


def _invoice_file(event_key: str, context: dict[str, str]) -> list[tuple[str, bytes, str]]:
    """The invoice as a PDF. When its file cannot be read the email waits and is tried again."""
    number = context.get("invoice_number", "")
    if event_key != EmailTemplate.EVENT_INVOICE_READY or not number:
        return []
    from invoices.models import Invoice
    from invoices.services import read_invoice_pdf

    invoice = Invoice.objects.filter(
        invoice_number=number, order__order_number=context.get("order_number", "")
    ).first()
    if invoice is None:
        return []
    return [(f"{number.replace('/', '_')}.pdf", read_invoice_pdf(invoice), "application/pdf")]


def _send_from_template(
    event_key: str, recipient: str, subject: str, body: str, context: dict[str, str]
) -> None:
    from notifications.unsubscribe import OPTIONAL, unsubscribe_url

    stop = unsubscribe_url(recipient) if event_key in OPTIONAL else ""
    to_shop = event_key in TO_THE_SHOP
    message = body if to_shop else body + _signature()
    send_email(
        recipient=recipient,
        subject=subject,
        message=f"{message}\n\nUnsubscribe: {stop}" if stop else message,
        html=html_email(
            event_key=event_key,
            subject=subject,
            body=body,
            order=order_facts(context.get("order_number", "")),
            name=context.get("customer_name", ""),
            unsubscribe=stop,
        ),
        attachments=_invoice_file(event_key, context),
        reply_to=context.get("customer_email", "") if to_shop else "",
        unsubscribe=stop,
    )


def dispatch_notification(
    *,
    event_key: str,
    recipient_email: str,
    context: dict[str, Any],
    recipient_phone: str = "",
) -> NotificationLog:
    """Render admin-editable template, send email (and optional SMS), and log."""
    tpl = get_or_create_template(event_key)
    values = _context(context)
    subject = _public(tpl.subject_template).format_map(values)
    body = _public(tpl.body_template).format_map(values)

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
        _send_from_template(event_key, recipient_email, subject, body, values)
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
    from notifications.unsubscribe import OPTIONAL, has_opted_out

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
        context = _context(log.context or {})
        log.attempts += 1
        log.last_attempt_at = timezone.now()
        log.error_message = ""
        try:
            if tpl is not None:
                log.subject = _public(tpl.subject_template).format_map(context)[:200]
                log.body = _public(tpl.body_template).format_map(context)
            unwanted = log.event_key in OPTIONAL and has_opted_out(log.recipient)
            if (tpl is None or tpl.is_active) and not unwanted:
                if tpl is not None:
                    _send_from_template(
                        log.event_key, log.recipient, log.subject, log.body, context
                    )
                else:
                    send_email(
                        recipient=log.recipient,
                        subject=log.subject,
                        message=log.body,
                        html=html_email(
                            event_key=log.event_key, subject=log.subject, body=log.body
                        ),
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
