"""Failures that somebody must hear of although the customer gets a normal answer.

Sentry reports every error in the log and mails the owner. An exception that a view turns into
"please try again" is not in the log, so it is reported here. Each report comes at most once in
its time, because Sentry's free plan has a monthly limit. Never put customer data in a message.
"""

from __future__ import annotations

import logging
import urllib.error

from django.core.cache import cache

from common import counters

logger = logging.getLogger(__name__)

HOUR = 3600
DAY = 24 * HOUR
#: Anyone can send a false webhook, so one or two are nothing to report.
REFUSED_WEBHOOKS_TO_REPORT = 3


def report(message: str, *, every_seconds: int = DAY) -> None:
    if cache.add(f"reported:{message}", True, timeout=every_seconds):
        logger.error(message)


def payment_provider_failed(error: OSError | None = None) -> None:
    """Razorpay did not answer or refused the shop; without ``error`` its keys are missing."""
    counters.count(counters.PAYMENT_PROVIDER_ERRORS)
    if error is None:
        message = "Customers cannot pay: the Razorpay keys are missing"
    elif not isinstance(error, urllib.error.HTTPError) or error.code >= 500:
        message = "Customers cannot pay: Razorpay does not answer"
    elif error.code in (401, 403):
        message = f"Customers cannot pay: Razorpay refuses the shop's keys (HTTP {error.code})"
    else:
        message = f"Customers cannot pay: Razorpay refuses the request (HTTP {error.code})"
    report(message, every_seconds=HOUR)


def webhook_refused(source: str) -> None:
    """A message with a wrong signature or token: a false one, or the shop has the wrong secret."""
    counters.count(counters.WEBHOOK_REJECTED[source])
    key = f"refused-webhooks:{source}"
    try:
        cache.add(key, 0, timeout=HOUR)
        refused = cache.incr(key)
    except ValueError:  # it ran out in between, or the cache is down; /readyz reports that
        return
    if refused >= REFUSED_WEBHOOKS_TO_REPORT:
        report(f"Several {source} webhooks were refused: check the webhook secret")
