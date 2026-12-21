"""Nightly clean-up of shopping data nobody needs any more (PROD-095)."""

from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.conf import settings

from cart.services import purge_guest_carts
from checkout.services import purge_old_checkout_sessions


@shared_task
def purge_old_shopping_data_task() -> dict[str, int]:
    # Sessions first: an open one names its cart.
    sessions = purge_old_checkout_sessions(
        older_than=timedelta(days=settings.RETENTION_CHECKOUT_SESSION_DAYS)
    )
    carts = purge_guest_carts(older_than=timedelta(days=settings.RETENTION_GUEST_CART_DAYS))
    return {"checkout_sessions": sessions, "guest_carts": carts}
