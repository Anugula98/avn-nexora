""" "Notify me": one email when a variant that was sold out is in stock again.

A periodic job reads the stock figures, so nothing in the stock code has to know about this.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from catalog.models import ProductVariant, StockAlert
from inventory.services import get_stock_status_map
from notifications.events import queue_email


def _in_stock(variant_ids: list[int]) -> set[int]:
    stock = get_stock_status_map(variant_ids)
    return {pk for pk, row in stock.items() if row["status"] == "in_stock"}


def request_alert(*, variant_id: int, email: str) -> None:
    """Save the request. A second one for the same variant and address changes nothing."""
    from catalog.services import public_products  # catalog.services imports catalog.tasks

    variant = ProductVariant.objects.filter(
        pk=variant_id, is_active=True, product__in=public_products()
    ).first()
    if variant is None:
        raise ValidationError("This product is no longer available.")
    if _in_stock([variant.pk]):
        raise ValidationError("This product is in stock now. Reload the page to buy it.")
    try:
        with transaction.atomic():
            StockAlert.objects.get_or_create(
                variant=variant, email=email.strip().lower(), notified_at=None
            )
    except IntegrityError:
        pass  # the same request arrived twice at once


def send_due_alerts(limit: int = 500) -> int:
    """Queue the email of every open request whose variant is in stock; returns how many."""
    open_alerts = StockAlert.objects.filter(
        notified_at__isnull=True, variant__is_active=True, variant__product__is_active=True
    )
    waiting = list(open_alerts.order_by().values_list("variant_id", flat=True).distinct())
    ready = _in_stock(waiting)
    if not ready:
        return 0
    with transaction.atomic():
        due = list(
            open_alerts.filter(variant_id__in=ready)
            .select_for_update(skip_locked=True, of=("self",))
            .select_related("variant__product")
            .order_by("created_at", "id")[:limit]
        )
        now = timezone.now()
        for alert in due:
            product = alert.variant.product
            link = f"{settings.FRONTEND_URL}/products/{product.slug}?sku={alert.variant.sku}"
            name = f"{product.name} ({alert.variant.title})"
            queue_email(
                recipients=[alert.email],
                subject=f"Back in stock: {name}",
                body=(
                    f"{name} is back in stock.\n\nSee it here: {link}\n\n"
                    "You asked for this email on our product page. We will not send another one "
                    "for this request."
                ),
            )
            alert.notified_at = now
        StockAlert.objects.bulk_update(due, ["notified_at"])
    return len(due)


def alerts_for_email(email: str) -> list[dict[str, Any]]:
    return [
        {
            "sku": alert.variant.sku,
            "created_at": alert.created_at.isoformat(),
            "notified_at": alert.notified_at.isoformat() if alert.notified_at else None,
        }
        for alert in StockAlert.objects.filter(email=email.lower()).select_related("variant")
    ]


def delete_alerts_for_email(email: str) -> None:
    StockAlert.objects.filter(email=email.lower()).delete()
