from __future__ import annotations

from celery import shared_task

from shipping.services import poll_active_shipments


@shared_task
def poll_shipment_tracking_task() -> int:
    return poll_active_shipments()
