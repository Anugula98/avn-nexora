from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.conf import settings

from common import alarms
from payments.models import PaymentEvent, ReconciliationMismatch
from payments.services import (
    expire_unpaid_orders,
    issue_missing_invoices,
    process_payment_event,
    process_waiting_events,
    purge_processed_payment_events,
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
    # After an outage a payment may be waiting: take it before its order is cancelled as unpaid.
    process_waiting_events()
    return expire_unpaid_orders()


@shared_task
def catch_up_payments_task() -> int:
    """Every 5 minutes: finish payments and invoices whose job was lost in an outage."""
    grace = timedelta(minutes=5)  # leave time for the normal job
    return process_waiting_events(older_than=grace) + issue_missing_invoices(older_than=grace)


@shared_task
def reconcile_payments_task() -> int:
    found = reconcile_payments()
    if ReconciliationMismatch.objects.filter(resolved=False).exists():
        alarms.report("A payment or refund differs from Razorpay: see the payment differences")
    return found


@shared_task
def purge_processed_payment_events_task() -> int:
    """Nightly (PROD-095)."""
    return purge_processed_payment_events(
        older_than=timedelta(days=settings.RETENTION_PAYMENT_EVENT_DAYS)
    )
