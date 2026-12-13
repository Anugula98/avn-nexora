"""Record domain events, and hand them to their handlers.

Delivery is at least once. A handler's own database writes are kept or undone together with the mark
that it ran, so those happen exactly once. A handler that calls another system must pass on
``event.event_id``, so that system can ignore a repeat after a crash.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from datetime import timedelta
from typing import Any

from django.db import models, transaction
from django.utils import timezone

from events.handlers import HANDLERS
from events.models import DomainEvent

logger = logging.getLogger(__name__)

#: Payloads hold ids, numbers, amounts and statuses. Never secrets, card data or personal data.
FORBIDDEN_KEY = re.compile(
    r"token|secret|password|passwd|signature|api_?key|otp|cvv|card|\bpan\b|email|phone|address"
    r"|recipient|customer_name",
    re.IGNORECASE,
)
MAX_RETRY_DELAY = timedelta(hours=1)


def _forbidden_keys(value: Any) -> list[str]:
    if isinstance(value, Mapping):
        return [str(k) for k in value if FORBIDDEN_KEY.search(str(k))] + [
            key for item in value.values() for key in _forbidden_keys(item)
        ]
    if isinstance(value, list | tuple):
        return [key for item in value for key in _forbidden_keys(item)]
    return []


def emit(
    event_type: str,
    aggregate: models.Model,
    payload: dict[str, Any] | None = None,
    *,
    actor: Any = None,
) -> DomainEvent:
    """Save an event about ``aggregate``. Call it in the transaction that makes the change."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("emit() must run in the same transaction as the change it reports.")
    if forbidden := _forbidden_keys(payload or {}):
        raise ValueError(f"Not allowed in an event payload: {', '.join(forbidden)}")
    return DomainEvent.objects.create(
        event_type=event_type,
        aggregate_type=aggregate._meta.label,
        aggregate_id=str(aggregate.pk),
        payload=payload or {},
        actor=actor if getattr(actor, "is_authenticated", False) else None,
    )


def publish_pending_events(*, limit: int = 500) -> int:
    """Run the handlers of events that are due, oldest first. Returns how many were finished.

    A failed event is tried again later, with growing pauses, and does not hold up the others.
    """
    due = list(
        DomainEvent.objects.filter(processed=False, next_attempt_at__lte=timezone.now())
        .order_by("id")
        .values_list("pk", flat=True)[:limit]
    )
    return sum(_publish_one(pk) for pk in due)


@transaction.atomic
def _publish_one(pk: int) -> bool:
    # A second publisher skips an event that is being handled, and one that is already done.
    event = (
        DomainEvent.objects.select_for_update(skip_locked=True, of=("self",))
        .filter(pk=pk, processed=False)
        .first()
    )
    if event is None:
        return False
    done: list[str] = list(event.handled_by)
    error = ""
    for name, handler in HANDLERS.items():
        if name in done:
            continue
        try:
            with transaction.atomic():
                handler(event)
            done.append(name)
        except Exception as exc:  # noqa: BLE001 - any handler failure means "try again later"
            error = f"{name}: {type(exc).__name__}"
            logger.exception("Event handler %s failed for event %s", name, event.event_id)
    now = timezone.now()
    if not error:
        DomainEvent.objects.filter(pk=pk).update(
            handled_by=done, processed=True, processed_at=now, last_error=""
        )
        return True
    delay = min(timedelta(minutes=2 ** min(event.attempts, 10)), MAX_RETRY_DELAY)
    DomainEvent.objects.filter(pk=pk).update(
        handled_by=done,
        attempts=event.attempts + 1,
        last_error=error[:255],
        next_attempt_at=now + delay,
    )
    return False
