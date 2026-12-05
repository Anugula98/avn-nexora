from __future__ import annotations

from celery import shared_task

from payments.services import (
    expire_unpaid_orders,
    process_payment_event,
    reconcile_payments,
)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def process_payment_event_task(self: object, event_id: int) -> bool:
    return process_payment_event(event_id)


@shared_task
def expire_unpaid_orders_task() -> int:
    return expire_unpaid_orders()


@shared_task
def reconcile_payments_task() -> int:
    return reconcile_payments()
