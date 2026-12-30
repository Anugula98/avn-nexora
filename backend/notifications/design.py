"""The look of customer emails: turns an email's words into a page in the shop's style.

The words stay in EmailTemplate, where staff edit them. This module adds the frame, the progress of
the order, its products, the amounts and the address. Mail programs ignore style sheets, so the
template styles every element by itself, and it needs no pictures to be readable.
"""

from __future__ import annotations

import re
from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone

from notifications.models import EmailTemplate

URL = r"https?://\S+"
#: "Track it: https://..." on a line of its own becomes a button with those words.
BUTTON = re.compile(rf"^(?:(?P<label>[^:\n]{{1,60}}):\s*)?(?P<url>{URL})$")

#: The same names as on the order page of the shop (frontend OrderProgress.tsx).
STEPS = ("Order placed", "Payment confirmed", "Packed & Processed", "Shipped", "Delivered")
#: How many steps are done when the email of this kind goes out.
STEPS_DONE = {
    EmailTemplate.EVENT_ORDER_PAID: 2,
    EmailTemplate.EVENT_ORDER_PROCESSING: 3,
    EmailTemplate.EVENT_ORDER_SHIPPED: 4,
    EmailTemplate.EVENT_OUT_FOR_DELIVERY: 4,
    EmailTemplate.EVENT_DELIVERY_FAILED: 4,
    EmailTemplate.EVENT_ORDER_DELIVERED: 5,
}
HEADINGS = {
    EmailTemplate.EVENT_ORDER_PLACED: "We have your order",
    EmailTemplate.EVENT_ORDER_PAID: "Thank you for your order",
    EmailTemplate.EVENT_ORDER_PROCESSING: "We are preparing your order",
    EmailTemplate.EVENT_ORDER_SHIPPED: "Your order is on its way",
    EmailTemplate.EVENT_OUT_FOR_DELIVERY: "Arriving today",
    EmailTemplate.EVENT_ORDER_DELIVERED: "Your order was delivered",
    EmailTemplate.EVENT_ORDER_CANCELLED: "Your order is cancelled",
    EmailTemplate.EVENT_PAYMENT_EXPIRED: "Your order was not completed",
    EmailTemplate.EVENT_RETURN_REQUESTED: "We have your return request",
    EmailTemplate.EVENT_RETURN_APPROVED: "Your return is approved",
    EmailTemplate.EVENT_RETURN_REJECTED: "About your return",
    EmailTemplate.EVENT_REFUND_ISSUED: "Your refund is on its way",
    EmailTemplate.EVENT_INVOICE_READY: "Your invoice",
    EmailTemplate.EVENT_DELIVERY_DELAYED: "Your order is running late",
    EmailTemplate.EVENT_REVIEW_REQUEST: "How is your order?",
    EmailTemplate.EVENT_CART_REMINDER: "You left something in your cart",
    EmailTemplate.EVENT_QUOTE_EXPIRING: "Your quote ends soon",
    EmailTemplate.EVENT_WELCOME: "Welcome",
    EmailTemplate.EVENT_ORDER_ALERT: "You have a new order",
    EmailTemplate.EVENT_DELIVERY_FAILED: "The courier could not deliver",
    EmailTemplate.EVENT_DELIVERY_FAILED_ALERT: "A delivery failed",
}
#: Emails that repeat neither the products nor the amounts.
SHORT = {EmailTemplate.EVENT_INVOICE_READY, EmailTemplate.EVENT_REVIEW_REQUEST}
#: Emails to the shop itself: no greeting to the customer and no "need help".
TO_THE_SHOP = {EmailTemplate.EVENT_ORDER_ALERT, EmailTemplate.EVENT_DELIVERY_FAILED_ALERT}
#: Emails that say where the parcel goes.
WITH_ADDRESS = {
    EmailTemplate.EVENT_ORDER_PAID,
    EmailTemplate.EVENT_ORDER_PROCESSING,
    EmailTemplate.EVENT_ORDER_SHIPPED,
    EmailTemplate.EVENT_OUT_FOR_DELIVERY,
    EmailTemplate.EVENT_ORDER_ALERT,
    EmailTemplate.EVENT_DELIVERY_FAILED,
    EmailTemplate.EVENT_DELIVERY_FAILED_ALERT,
}

#: Emails that are not about one order.
WITHOUT_ORDER = {
    EmailTemplate.EVENT_CART_REMINDER,
    EmailTemplate.EVENT_QUOTE_EXPIRING,
    EmailTemplate.EVENT_WELCOME,
}


def rupees(value: Any) -> str:
    """An amount as people write it in India: ₹1,23,456.00."""
    amount = Decimal(str(value)).quantize(Decimal("0.01"))
    whole, paise = f"{abs(amount):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    while head:
        head, tail = head[:-2], f"{head[-2:]},{tail}"
    return f"{'-' if amount < 0 else ''}₹{tail}.{paise}"


def _blocks(body: str) -> list[dict[str, str]]:
    """The paragraphs of the email's words. A link on a line of its own is a button."""
    blocks: list[dict[str, str]] = []
    for paragraph in re.split(r"\n\s*\n", body.strip()):
        text: list[str] = []
        for line in paragraph.splitlines():
            match = BUTTON.match(line.strip())
            if match is None:
                text.append(line)
                continue
            if text:
                blocks.append({"text": "\n".join(text)})
                text = []
            blocks.append({"url": match["url"], "label": match["label"] or "Open"})
        if text:
            blocks.append({"text": "\n".join(text)})
    return blocks


def _picture(line: Any) -> str:
    url = str(line.variant.picture_url() or "") if line.variant else ""
    return url if url.startswith("https://") else ""  # a mail program cannot open other addresses


def order_facts(order_number: str) -> dict[str, Any] | None:
    """What the email shows of the order; None when there is no such order any more."""
    from orders.models import Order

    order = (
        Order.objects.select_related("shipping_address")
        .prefetch_related("lines__variant__product__media_links__media_asset")
        .filter(order_number=order_number)
        .first()
    )
    if order is None:
        return None
    totals = [("Subtotal", rupees(order.subtotal_inr))]
    if order.discount_inr:
        totals.append(("Discount", f"-{rupees(order.discount_inr)}"))
    if order.tax_inr:
        totals.append(("GST", rupees(order.tax_inr)))
    totals.append(("Delivery", rupees(order.shipping_inr) if order.shipping_inr else "Free"))
    address = getattr(order, "shipping_address", None)
    return {
        "number": order.order_number,
        "name": order.customer_name,
        "lines": [
            {
                "name": line.name,
                "detail": " · ".join(
                    part
                    for part in (
                        line.variant_title,
                        f"Your text: {line.personal_text}" if line.personal_text else "",
                    )
                    if part
                ),
                "quantity": line.quantity,
                "total": rupees(line.line_total_inr),
                "picture": _picture(line),
            }
            for line in order.lines.all()
        ],
        "totals": totals,
        "total": rupees(order.total_inr),
        "expected": order.expected_delivery_date,
        "address": [
            part
            for part in (
                address.recipient_name,
                address.line1,
                address.line2,
                f"{address.city}, {address.state} {address.pin_code}",
            )
            if part.strip()
        ]
        if address
        else [],
    }


def sample_order() -> dict[str, Any]:
    """A made-up order for the preview in Django admin."""
    return {
        "number": "AVN-20261228-SAMPLE",
        "name": "Asha",
        "lines": [
            {
                "name": "PLA+ Filament",
                "detail": "Jet Black, 1 kg",
                "quantity": 1,
                "total": rupees("649.00"),
                "picture": "",
            }
        ],
        "totals": [("Subtotal", rupees("649.00")), ("Delivery", rupees("99.00"))],
        "total": rupees("748.00"),
        "expected": timezone.localdate() + timedelta(days=4),
        "address": ["Asha Rao", "12 Example Road", "Bengaluru, Karnataka 560001"],
    }


def html_email(
    *,
    event_key: str,
    subject: str,
    body: str,
    order: dict[str, Any] | None = None,
    name: str = "",
    unsubscribe: str = "",
) -> str:
    from checkout.sellers import public_company

    done = STEPS_DONE.get(event_key, 0)
    blocks = _blocks(body)
    # What the inbox shows after the subject.
    preview = next((" ".join(b["text"].split()) for b in blocks if "text" in b), "")
    return render_to_string(
        "notifications/email.html",
        {
            "company": public_company("emails"),
            "shop_url": settings.FRONTEND_URL,
            "subject": subject,
            "heading": HEADINGS.get(event_key, subject),
            "preview": preview[:140],
            "blocks": blocks,
            "steps": [(name, number <= done) for number, name in enumerate(STEPS, 1)]
            if done
            else [],
            "order": order,
            "name": "" if event_key in TO_THE_SHOP else (order or {}).get("name") or name,
            "to_the_shop": event_key in TO_THE_SHOP,
            "unsubscribe": unsubscribe,
            "show_lines": bool(order) and event_key not in SHORT,
            "show_address": bool(order) and event_key in WITH_ADDRESS,
        },
    )
