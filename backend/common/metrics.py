from __future__ import annotations

import hmac
import logging
from datetime import timedelta

import redis
from django.conf import settings
from django.core.cache import cache
from django.db.models import Min
from django.http import Http404, HttpRequest, HttpResponse
from django.utils import timezone

from common import counters
from common.models import DeadLetterTask
from events.models import DomainEvent
from inventory.reconciliation import LAST_CHECK_KEY
from labelprint.services import health_metrics as label_health
from manufacturing.models import PrintJob
from orders.models import Order
from payments.models import Payment, PaymentEvent, ReconciliationMismatch
from payments.services import payments_without_invoice
from support.models import SupportTicket

logger = logging.getLogger(__name__)

# Celery queues consumed by the workers (config/settings/base.py CELERY_TASK_ROUTES).
BROKER_QUEUES = ("celery", "analysis")


def broker_queue_depths() -> dict[str, int] | None:
    """Messages waiting in each Celery queue, or None when the broker cannot be read.

    A growing depth with no worker draining it is the "stuck queue" signal.
    """
    url = getattr(settings, "CELERY_BROKER_URL", "") or ""
    if not url.startswith(("redis://", "rediss://")):
        return None
    try:
        client = redis.Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)
        # Synchronous client: llen returns an int (the stub also allows an awaitable).
        return {queue: int(client.llen(queue)) for queue in BROKER_QUEUES}  # type: ignore[arg-type]
    except redis.RedisError:
        logger.warning("Could not read Celery queue depth from the broker", exc_info=True)
        return None


def _authorised(request: HttpRequest, token: str) -> bool:
    header = request.headers.get("Authorization", "")
    scheme, _, presented = header.partition(" ")
    return scheme == "Bearer" and hmac.compare_digest(presented.encode(), token.encode())


def _gauge(name: str, help_text: str, value: float, *, kind: str = "gauge") -> list[str]:
    return [f"# HELP {name} {help_text}", f"# TYPE {name} {kind}", f"{name} {value}"]


def _health_lines() -> list[str]:
    """What the alerts in infrastructure/observability/prometheus-alerts.yml watch (A4)."""
    now = timezone.now()
    counts = counters.read_all()
    oldest = DomainEvent.objects.filter(processed=False).aggregate(at=Min("occurred_at"))["at"]
    cancelled = Order.objects.filter(status=Order.STATUS_CANCELLED).values("pk")
    lines = [
        *_gauge(
            "avn_http_server_errors_total", "Answers with a 5xx status.",
            counts[counters.SERVER_ERRORS], kind="counter",
        ),
        *_gauge(
            "avn_payment_provider_errors_total", "Requests the payment provider did not answer.",
            counts[counters.PAYMENT_PROVIDER_ERRORS], kind="counter",
        ),
        "# HELP avn_webhooks_rejected_total Webhooks refused for a wrong signature or token.",
        "# TYPE avn_webhooks_rejected_total counter",
        *(
            f'avn_webhooks_rejected_total{{source="{source}"}} {counts[name]}'
            for source, name in counters.WEBHOOK_REJECTED.items()
        ),
        *_gauge(
            "avn_payment_events_stuck", "Payment webhooks not processed 10 minutes after arrival.",
            PaymentEvent.objects.filter(
                processed=False, created_at__lte=now - timedelta(minutes=10)
            ).count(),
        ),
        *_gauge(
            "avn_paid_orders_without_invoice", "Paid orders with no invoice after 15 minutes.",
            payments_without_invoice(older_than=timedelta(minutes=15))
            .exclude(order_id__in=cancelled)
            .count(),
        ),
        *_gauge(
            "avn_payment_mismatches_unresolved", "Open differences with the payment provider.",
            ReconciliationMismatch.objects.filter(resolved=False).count(),
        ),
        *_gauge(
            "avn_domain_event_oldest_waiting_seconds",
            "Age of the oldest event the worker has not handled. Grows while no worker runs.",
            round((now - oldest).total_seconds()) if oldest else 0,
        ),
    ]
    labels = label_health()
    lines += [
        *_gauge(
            "avn_label_agents_silent", "Active print agents that have not called for 5 minutes.",
            labels["agents_silent"],
        ),
        *_gauge(
            "avn_label_print_tasks_waiting",
            "Thermal print orders still queued 5 minutes after they were made.",
            labels["tasks_waiting"],
        ),
        *_gauge(
            "avn_label_print_tasks_stuck",
            "Thermal print orders sent to an agent that never reported back.",
            labels["tasks_stuck"],
        ),
        *_gauge(
            "avn_label_print_tasks_failed_total", "Thermal print orders the agent reported failed.",
            labels["tasks_failed"], kind="counter",
        ),
        *_gauge(
            "avn_label_signing_problem",
            "1 while label printing is on but print orders cannot be signed (avn.W007).",
            labels["signing_problem"],
        ),
    ]
    if check := cache.get(LAST_CHECK_KEY):
        lines += _gauge(
            "avn_stock_mismatches", "Differences found by the last daily stock check.",
            check["mismatches"],
        )
        lines += _gauge(
            "avn_stock_check_timestamp_seconds", "When the last stock check finished.",
            round(check["at"]),
        )
    return lines


def prometheus_metrics_view(request: HttpRequest) -> HttpResponse:
    """Expose Prometheus text-format metrics for orders, payments, queue depth, and SLAs.

    The endpoint is reachable through the public proxy, so it requires the scrape token
    (`METRICS_TOKEN`, sent as `Authorization: Bearer ...`) and is off when none is configured.
    """
    token = getattr(settings, "METRICS_TOKEN", "")
    if not token:
        raise Http404
    if not _authorised(request, token):
        response = HttpResponse("Unauthorized\n", status=401, content_type="text/plain")
        response["WWW-Authenticate"] = 'Bearer realm="metrics"'
        return response

    orders_total = Order.objects.count()
    payment_failures = Payment.objects.filter(status=Payment.STATUS_FAILED).count()
    failed_attempts = PaymentEvent.objects.filter(event_type="payment.failed").count()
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
        "# HELP avn_payment_failed_attempts_total Failed payment attempts reported by the gateway,"
        " including ones later retried successfully.",
        "# TYPE avn_payment_failed_attempts_total gauge",
        f"avn_payment_failed_attempts_total {failed_attempts}",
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
    lines += _health_lines()
    depths = broker_queue_depths()
    lines += [
        "# HELP avn_celery_broker_up Whether the Celery broker could be read (1) or not (0).",
        "# TYPE avn_celery_broker_up gauge",
        f"avn_celery_broker_up {0 if depths is None else 1}",
    ]
    if depths is not None:
        lines += [
            "# HELP avn_celery_queue_depth Messages waiting in a Celery queue.",
            "# TYPE avn_celery_queue_depth gauge",
            *(
                f'avn_celery_queue_depth{{queue="{queue}"}} {depth}'
                for queue, depth in depths.items()
            ),
        ]
    return HttpResponse(
        "\n".join(lines) + "\n",
        content_type="text/plain; version=0.0.4; charset=utf-8",
    )
