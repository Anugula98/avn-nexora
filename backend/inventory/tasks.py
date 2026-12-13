from __future__ import annotations

from celery import shared_task

from inventory.reconciliation import report_stock_mismatches
from inventory.services import release_expired_reservations


@shared_task
def release_expired_reservations_task() -> int:
    """Periodic Celery task to release expired cart reservations."""
    return release_expired_reservations()


@shared_task
def reconcile_stock_task() -> int:
    """Daily: compare stock with the ledger and alert on differences (never corrects)."""
    return report_stock_mismatches()
