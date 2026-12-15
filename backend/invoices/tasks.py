from __future__ import annotations

from celery import shared_task

from invoices.services import issue_invoice_for_order
from orders.models import Order


@shared_task
def issue_invoice_for_order_task(order_id: int, buyer_gstin: str = "") -> str:
    if Order.objects.filter(pk=order_id, status=Order.STATUS_CANCELLED).exists():
        return ""  # this job ran late: the order was cancelled and refunded in the meantime
    inv = issue_invoice_for_order(order_id=order_id, buyer_gstin=buyer_gstin)
    return inv.invoice_number
