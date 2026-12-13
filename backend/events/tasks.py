from __future__ import annotations

from celery import shared_task

from events.services import publish_pending_events


@shared_task
def publish_events_task() -> int:
    """Every minute: hand new events to their handlers, and retry the failed ones that are due."""
    return publish_pending_events()
