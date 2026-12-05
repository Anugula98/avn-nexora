from __future__ import annotations

from celery import shared_task

from inventory.services import release_expired_reservations


@shared_task
def release_expired_reservations_task() -> int:
    """Periodic Celery task to release expired cart reservations."""
    return release_expired_reservations()
