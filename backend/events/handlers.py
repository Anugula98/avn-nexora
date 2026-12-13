"""What happens with each event. Only logging for now.

The names are stored on events as "already handled": do not rename one.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from events.models import DomainEvent

logger = logging.getLogger(__name__)


def log_event(event: DomainEvent) -> None:
    logger.info(
        "domain_event %s %s(%s) id=%s",
        event.event_type,
        event.aggregate_type,
        event.aggregate_id,
        event.event_id,
    )


HANDLERS: dict[str, Callable[[DomainEvent], None]] = {"log": log_event}
