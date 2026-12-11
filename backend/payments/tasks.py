from __future__ import annotations

from celery import shared_task

from payments.models import PaymentEvent
from payments.services import (
    expire_unpaid_orders,
    process_payment_event,
    reconcile_payments,
)


class EventNotReadyError(Exception):
    """A refund webhook arrived before the refund row was committed; try again shortly."""


@shared_task(
    bind=True,
    autoretry_for=(EventNotReadyError,),
    max_retries=5,
    retry_backoff=10,
    retry_jitter=True,
)
def process_payment_event_task(self: object, event_id: int) -> bool:
    if process_payment_event(event_id):
        return True
    if PaymentEvent.objects.filter(pk=event_id, processed=False).exists():
        # After the retries, the daily reconciliation still settles the refund.
        raise EventNotReadyError(event_id)
    return False


@shared_task
def expire_unpaid_orders_task() -> int:
    return expire_unpaid_orders()


@shared_task
def reconcile_payments_task() -> int:
    return reconcile_payments()
