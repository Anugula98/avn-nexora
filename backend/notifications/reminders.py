"""Emails that go out because time has passed, not because something changed.

An hourly job looks who is due. Each email is sent once, and only between 10 am and 7 pm. Every
search has a last day as well as a first: after a break of weeks nobody gets old news.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, time, timedelta
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from common.flags import is_enabled
from notifications.events import notify_customer, notify_order
from notifications.models import EmailTemplate, NotificationLog
from notifications.unsubscribe import has_opted_out

logger = logging.getLogger(__name__)

FIRST_HOUR, LAST_HOUR = 10, 19
REVIEW_AFTER, REVIEW_UNTIL = timedelta(days=5), timedelta(days=14)
#: Somebody who orders every week is not asked every week.
REVIEW_PAUSE = timedelta(days=14)
CART_AFTER, CART_UNTIL = timedelta(hours=24), timedelta(hours=72)
CART_PAUSE = timedelta(days=30)
LATE_UNTIL = timedelta(days=7)
QUOTE_BEFORE = timedelta(hours=48)
MOST_PRODUCTS = 5


def _sent(event_key: str, **context: str) -> bool:
    names = {f"context__{name}": value for name, value in context.items()}
    return NotificationLog.objects.filter(event_key=event_key, **names).exists()


def _sent_since(event_key: str, email: str, since: datetime) -> bool:
    return NotificationLog.objects.filter(
        event_key=event_key, recipient__iexact=email, created_at__gte=since
    ).exists()


def _switched_off(event_key: str) -> bool:
    """Nothing is saved for a switched-off email: after switching it on, new cases count."""
    return EmailTemplate.objects.filter(event_key=event_key, is_active=False).exists()


def _button(text: str) -> str:
    """Words for a button: one line without a colon (notifications.design.BUTTON)."""
    return " ".join(text.replace(":", " ").split())[:60]


@transaction.atomic
def _ask_for_review(order_id: int, now: datetime) -> bool:
    from orders.models import Order
    from reviews.models import ProductReview

    event = EmailTemplate.EVENT_REVIEW_REQUEST
    order = Order.objects.select_for_update().get(pk=order_id)
    if (
        order.status != Order.STATUS_DELIVERED
        or _sent(event, order_number=order.order_number)
        or _sent_since(event, order.customer_email, now - REVIEW_PAUSE)
        or has_opted_out(order.customer_email)
    ):
        return False
    reviewed = set(
        ProductReview.objects.filter(customer_id=order.user_id).values_list("product_id", flat=True)
    )
    products = {
        line.variant.product_id: line.variant.product
        for line in order.lines.select_related("variant__product")
        if line.variant and line.variant.product.is_active
    }
    links = [
        f"{_button(f'Review {product.name}')}: "
        f"{settings.FRONTEND_URL}/products/{product.slug}#reviews"
        for pk, product in products.items()
        if pk not in reviewed
    ]
    if not links:
        return False
    notify_order(event, order, review_links="\n".join(links[:MOST_PRODUCTS]))
    return True


def send_review_requests(now: datetime) -> int:
    """Customers with an account: only they can write a review."""
    from orders.models import Order

    if _switched_off(EmailTemplate.EVENT_REVIEW_REQUEST):
        return 0
    due = (
        Order.objects.filter(
            status=Order.STATUS_DELIVERED, user__is_active=True, user__is_email_verified=True
        )
        .filter(
            status_history__to_status=Order.STATUS_DELIVERED,
            status_history__created_at__gte=now - REVIEW_UNTIL,
            status_history__created_at__lte=now - REVIEW_AFTER,
        )
        .distinct()
        .values_list("pk", flat=True)
    )
    return sum(_ask_for_review(pk, now) for pk in list(due))


@transaction.atomic
def _remind_of_cart(cart_id: int, now: datetime) -> bool:
    from cart.models import Cart
    from catalog.services import get_variants_by_ids
    from inventory.services import get_stock_status_map
    from orders.models import Order

    event = EmailTemplate.EVENT_CART_REMINDER
    cart = Cart.objects.select_for_update().filter(pk=cart_id).first()
    user = (
        get_user_model()
        .objects.filter(
            pk=cart.user_id, is_active=True, is_staff=False, is_email_verified=True
        )
        .first()
        if cart
        else None
    )
    if cart is None or user is None or has_opted_out(user.email):
        return False
    items = list(cart.items.all())
    changed = max((item.updated_at for item in items), default=now)
    if (
        changed > now - CART_AFTER
        or _sent_since(event, user.email, now - CART_PAUSE)
        # Bought since then, or is at the payment right now.
        or Order.objects.filter(user_id=user.pk, created_at__gte=changed).exists()
    ):
        return False
    ids = [item.variant_id for item in items]
    variants, stock = get_variants_by_ids(ids), get_stock_status_map(ids)
    names = []
    for item in items:
        variant = variants.get(item.variant_id)
        if (
            variant
            and variant["is_active"]
            and stock.get(item.variant_id, {}).get("status") == "in_stock"
        ):
            detail = f", {variant['title']}" if variant["title"] else ""
            if item.personal_text and variant["personal_text_label"]:
                detail += f", “{item.personal_text}”"
            names.append(f"{item.quantity} x {variant['product_name']}{detail}")
    if not names:
        return False
    more = len(names) - MOST_PRODUCTS
    lines = [*names[:MOST_PRODUCTS], *([f"and {more} more"] if more > 0 else [])]
    notify_customer(
        event,
        user.email,
        customer_name=user.full_name,
        cart_items="\n".join(lines),
        cart_link=f"{settings.FRONTEND_URL}/cart",
    )
    return True


def send_cart_reminders(now: datetime) -> int:
    """Not while ordering is paused: nobody could buy what is in the cart."""
    from cart.models import Cart

    if is_enabled("ordering_paused") or _switched_off(EmailTemplate.EVENT_CART_REMINDER):
        return 0
    due = (
        Cart.objects.filter(user_id__isnull=False)
        .annotate(changed=Max("items__updated_at"))
        .filter(changed__gte=now - CART_UNTIL, changed__lte=now - CART_AFTER)
        .values_list("pk", flat=True)
    )
    return sum(_remind_of_cart(pk, now) for pk in list(due))


@transaction.atomic
def _tell_delay(order_id: int, waiting: tuple[str, ...]) -> bool:
    from orders.models import Order

    event = EmailTemplate.EVENT_DELIVERY_DELAYED
    order = Order.objects.select_for_update().get(pk=order_id)
    if (
        order.status not in waiting
        or order.expected_delivery_date is None
        or _sent(event, order_number=order.order_number)
    ):
        return False
    notify_order(event, order, expected_date=f"{order.expected_delivery_date:%d %B %Y}")
    return True


def send_delay_notices(now: datetime) -> int:
    from orders.models import Order

    if _switched_off(EmailTemplate.EVENT_DELIVERY_DELAYED):
        return 0
    waiting = (Order.STATUS_PAID, Order.STATUS_PROCESSING, Order.STATUS_SHIPPED)
    today = timezone.localdate(now)
    late = Order.objects.filter(
        status__in=waiting,
        expected_delivery_date__lt=today,
        expected_delivery_date__gte=today - LATE_UNTIL,
    ).values_list("pk", flat=True)
    return sum(_tell_delay(pk, waiting) for pk in list(late))


@transaction.atomic
def _remind_of_quote(quote_id: Any) -> bool:
    from quotations.models import QuoteRequest

    event = EmailTemplate.EVENT_QUOTE_EXPIRING
    quote = QuoteRequest.objects.select_for_update().get(pk=quote_id)
    if quote.status != QuoteRequest.STATUS_QUOTED or quote.expires_at is None:
        return False
    until = f"{timezone.localtime(quote.expires_at):%d %B %Y, %H:%M}"
    if _sent(event, quote_number=quote.quote_number, valid_until=until):
        return False
    notify_customer(
        event,
        quote.customer_email,
        customer_name=quote.customer.full_name,
        quote_number=quote.quote_number,
        total_inr=quote.final_total_inr or "",
        valid_until=until,
        quote_link=f"{settings.FRONTEND_URL}/quotes/{quote.pk}",
    )
    return True


def send_quote_reminders(now: datetime) -> int:
    """Not for a quote of the last day: that one was only just emailed."""
    from quotations.models import QuoteRequest

    if _switched_off(EmailTemplate.EVENT_QUOTE_EXPIRING):
        return 0
    due = QuoteRequest.objects.filter(
        status=QuoteRequest.STATUS_QUOTED,
        expires_at__gt=now,
        expires_at__lte=now + QUOTE_BEFORE,
        updated_at__lte=now - timedelta(hours=24),
    ).values_list("pk", flat=True)
    return sum(_remind_of_quote(pk) for pk in list(due))


def send_reminders(now: datetime | None = None) -> int:
    """Everything that is due now. One kind that fails does not hold up the others."""
    now = now or timezone.now()
    if not time(FIRST_HOUR) <= timezone.localtime(now).time() < time(LAST_HOUR):
        return 0
    jobs: tuple[Callable[[datetime], int], ...] = (
        send_review_requests,
        send_cart_reminders,
        send_delay_notices,
        send_quote_reminders,
    )
    sent, failed = 0, None
    for job in jobs:
        try:
            sent += job(now)
        except Exception as exc:  # noqa: BLE001 - raised again below, after the others
            logger.exception("%s failed", job.__name__)
            failed = exc
    if failed is not None:
        raise failed
    return sent
