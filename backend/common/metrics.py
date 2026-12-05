from __future__ import annotations

from django.http import HttpRequest, HttpResponse

from common.models import DeadLetterTask
from manufacturing.models import PrintJob
from orders.models import Order
from payments.models import Payment
from support.models import SupportTicket


def prometheus_metrics_view(request: HttpRequest) -> HttpResponse:
    """Expose Prometheus text-format metrics for orders, payments, queue depth, and SLAs."""
    orders_total = Order.objects.count()
    payment_failures = Payment.objects.filter(status=Payment.STATUS_FAILED).count()
    dlq_total = DeadLetterTask.objects.count()
    mfg_queue_depth = PrintJob.objects.filter(
        status__in=[PrintJob.STATUS_QUEUED, PrintJob.STATUS_PRINTING]
    ).count()
    sla_breached = SupportTicket.objects.filter(sla_first_response_breached=True).count()

    lines = [
        "# HELP avn_orders_total Total number of orders.",
        "# TYPE avn_orders_total gauge",
        f"avn_orders_total {orders_total}",
        "# HELP avn_payment_failures_total Total number of failed payments.",
        "# TYPE avn_payment_failures_total gauge",
        f"avn_payment_failures_total {payment_failures}",
        "# HELP avn_dead_letter_tasks_total Total Celery dead-letter tasks.",
        "# TYPE avn_dead_letter_tasks_total gauge",
        f"avn_dead_letter_tasks_total {dlq_total}",
        "# HELP avn_manufacturing_queue_depth Active print jobs in queue or printing.",
        "# TYPE avn_manufacturing_queue_depth gauge",
        f"avn_manufacturing_queue_depth {mfg_queue_depth}",
        "# HELP avn_support_sla_breached_total Support tickets with first-response SLA breach.",
        "# TYPE avn_support_sla_breached_total gauge",
        f"avn_support_sla_breached_total {sla_breached}",
    ]
    return HttpResponse(
        "\n".join(lines) + "\n",
        content_type="text/plain; version=0.0.4; charset=utf-8",
    )
