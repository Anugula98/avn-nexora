"""Counts shared by every server process, read by /metrics. They live in the cache (Redis).

Counting must never break a request: while the cache is down, counts are lost. Monitoring then
reports the cache itself (avn_celery_broker_up, /readyz).
"""

from __future__ import annotations

import logging

from django.core.cache import cache

logger = logging.getLogger(__name__)

SERVER_ERRORS = "http_server_errors"
PAYMENT_PROVIDER_ERRORS = "payment_provider_errors"
WEBHOOK_REJECTED = {"payment": "webhook_rejected_payment", "shipping": "webhook_rejected_shipping"}


def _key(name: str) -> str:
    return f"metrics:count:{name}"


def count(name: str) -> None:
    try:
        cache.add(_key(name), 0, timeout=None)
        cache.incr(_key(name))
    except Exception:  # noqa: BLE001 - see the module docstring
        logger.warning("Could not count %s", name)


def read_all() -> dict[str, int]:
    """Every count, in one call: during a Redis outage each call costs a timeout."""
    names = [SERVER_ERRORS, PAYMENT_PROVIDER_ERRORS, *WEBHOOK_REJECTED.values()]
    found = cache.get_many([_key(name) for name in names]) or {}
    return {name: int(found.get(_key(name)) or 0) for name in names}
