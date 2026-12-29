"""What still works, and what is reported, while PostgreSQL, Redis, the payment provider or the
worker is down (A4 outage drills, scripts/ops/drill_stack.py)."""

from __future__ import annotations

import hashlib
import hmac
import io
import json
import logging
import re
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml
from django.conf import settings as django_settings
from django.core.cache import cache
from django.core.handlers.wsgi import WSGIHandler
from django.core.signals import request_started
from django.db import OperationalError as DatabaseDown
from django.db import close_old_connections
from django.test import RequestFactory, override_settings
from django.utils import timezone
from kombu.exceptions import OperationalError as QueueDown
from rest_framework.test import APIClient

from common import metrics
from common.testing import make_order
from events.models import DomainEvent
from integrations.payment import FakePaymentProvider
from inventory.models import InventoryLevel
from inventory.tasks import reconcile_stock_task
from invoices.models import Invoice
from orders.models import Order
from orders.tests.test_staff_admin import _paid_order
from payments.models import Payment, PaymentEvent, ReconciliationMismatch
from payments.services import initiate_payment
from payments.tasks import catch_up_payments_task, expire_unpaid_orders_task

TOKEN = "test-metrics-token"
ROOT = Path(django_settings.BASE_DIR).parent
# Far from the Sentry test: an error report holds the source lines around it.
EMAIL, STREET, SECRET = "asha@example.com", "10 MG Road", "private-value"
real = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def _clean(settings: Any, monkeypatch: Any) -> Any:
    settings.METRICS_TOKEN = TOKEN
    monkeypatch.setattr(metrics, "broker_queue_depths", lambda: {"celery": 0, "analysis": 0})
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def queue_down(monkeypatch: Any) -> None:
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise QueueDown("no Redis")

    monkeypatch.setattr("celery.app.task.Task.delay", refuse)
    monkeypatch.setattr("celery.app.task.Task.apply_async", refuse)


def _client() -> APIClient:
    return APIClient(raise_request_exception=False)


def _metric(name: str) -> float | None:
    body = _client().get("/metrics", HTTP_AUTHORIZATION=f"Bearer {TOKEN}").content.decode()
    found = re.search(rf"^{re.escape(name)} (\S+)$", body, re.M)
    return float(found.group(1)) if found else None


def _unpaid() -> tuple[Order, Payment]:
    order = _paid_order()
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_PENDING_PAYMENT)
    order.refresh_from_db()
    return order, initiate_payment(order=order)


def _verify(payment: Payment) -> Any:
    signature = FakePaymentProvider().sign_payment(payment.provider_order_id, "pay_1")
    return _client().post(
        "/api/v1/payments/verify/",
        {
            "provider_order_id": payment.provider_order_id,
            "provider_payment_id": "pay_1",
            "signature": signature,
        },
        format="json",
    )


def _webhook(payment: Payment, secret: str = FakePaymentProvider().secret) -> Any:
    body = json.dumps(
        {
            "event": "payment.captured",
            "event_id": "evt_1",
            "payload": {
                "payment": {"entity": {"id": "pay_1", "order_id": payment.provider_order_id}}
            },
        }
    ).encode()
    return _client().post(
        "/api/v1/payments/webhook/",
        data=body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=hmac.new(secret.encode(), body, hashlib.sha256).hexdigest(),
    )


# --- Redis down ---


@real
def test_payment_is_recorded_while_the_queue_is_down(queue_down: None) -> None:
    """The customer has paid: a missing invoice queue must not undo that."""
    order, payment = _unpaid()
    assert _verify(payment).status_code == 200
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID


@real
def test_webhook_is_processed_while_the_queue_is_down(queue_down: None) -> None:
    order, payment = _unpaid()
    assert _webhook(payment).status_code == 200
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert PaymentEvent.objects.get().processed


def test_queueing_gives_up_quickly() -> None:
    """Without Redis one payment request hung for 64 s, most of it on a result nobody reads."""
    assert django_settings.CELERY_TASK_IGNORE_RESULT is True
    assert django_settings.CELERY_BROKER_TRANSPORT_OPTIONS["socket_connect_timeout"] <= 3
    assert django_settings.CELERY_TASK_PUBLISH_RETRY_POLICY["max_retries"] <= 1


# --- after the outage ---


@real
def test_lost_invoice_and_webhook_jobs_are_caught_up(monkeypatch: Any) -> None:
    with monkeypatch.context() as down:
        # Accepted, then lost.
        down.setattr("celery.app.task.Task.apply_async", lambda *a, **k: None)
        order, payment = _unpaid()
        assert _webhook(payment).status_code == 200
        order.refresh_from_db()
        assert order.status == Order.STATUS_PENDING_PAYMENT
        PaymentEvent.objects.update(created_at=timezone.now() - timedelta(minutes=10))
        catch_up_payments_task()
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert not Invoice.objects.filter(order_id=order.pk).exists()  # that job was lost as well
    Payment.objects.update(captured_at=timezone.now() - timedelta(minutes=10))
    catch_up_payments_task()
    catch_up_payments_task()
    assert Invoice.objects.filter(order_id=order.pk).count() == 1


@real
def test_waiting_payment_is_taken_before_unpaid_orders_expire(monkeypatch: Any) -> None:
    """The worker was away for longer than an unpaid order may live; the customer had paid."""
    with monkeypatch.context() as down:
        down.setattr("celery.app.task.Task.apply_async", lambda *a, **k: None)
        order, payment = _unpaid()
        _webhook(payment)
    Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(hours=2))
    expire_unpaid_orders_task()
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID


@real
def test_one_broken_event_does_not_stop_the_others() -> None:
    order, payment = _unpaid()
    old = timezone.now() - timedelta(minutes=10)
    for key, target in (("bad", "order_unknown"), ("good", payment.provider_order_id)):
        PaymentEvent.objects.create(
            idempotency_key=key, event_type="payment.captured", provider_order_id=target,
            provider_payment_id="pay_1",
        )
    PaymentEvent.objects.update(created_at=old)
    catch_up_payments_task()
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID


# --- PostgreSQL down ---


@pytest.mark.django_db
def test_database_outage_is_a_503_with_a_clear_message(monkeypatch: Any) -> None:
    def down(*args: Any, **kwargs: Any) -> None:
        raise DatabaseDown("connection refused")

    monkeypatch.setattr("rest_framework.views.APIView.check_permissions", down)
    res = _client().get("/api/v1/catalog/products/")
    assert res.status_code == 503
    assert "temporarily unavailable" in res.json()["detail"]
    assert "refused" not in res.content.decode()


# --- what monitoring sees ---


@pytest.mark.django_db
def test_server_errors_are_counted(monkeypatch: Any) -> None:
    assert _metric("avn_http_server_errors_total") == 0

    def broken(*args: Any, **kwargs: Any) -> None:
        raise ValueError("bug")

    monkeypatch.setattr("rest_framework.views.APIView.check_permissions", broken)
    _client().get("/api/v1/catalog/products/")
    _client().get("/api/v1/catalog/products/")
    assert _metric("avn_http_server_errors_total") == 2


@pytest.mark.django_db
def test_payment_provider_outage_is_counted(monkeypatch: Any) -> None:
    order = make_order(status=Order.STATUS_PENDING_PAYMENT)

    def down(*args: Any, **kwargs: Any) -> None:
        raise ConnectionError("provider down")

    monkeypatch.setattr(FakePaymentProvider, "create_order", down)
    res = _client().post(
        f"/api/v1/payments/orders/{order.order_number}/initiate/",
        {"email": order.customer_email},
        format="json",
    )
    assert res.status_code == 503
    assert _metric("avn_payment_provider_errors_total") == 1


@pytest.mark.django_db
def test_failed_webhooks_are_reported() -> None:
    _, payment = _unpaid()
    assert _webhook(payment, secret="wrong").status_code == 400
    assert _metric('avn_webhooks_rejected_total{source="payment"}') == 1
    with override_settings(REQUIRE_SHIPPING_WEBHOOK_TOKEN=True):
        _client().post("/api/v1/shipping/webhook/", {}, format="json")
    assert _metric('avn_webhooks_rejected_total{source="shipping"}') == 1

    assert _metric("avn_payment_events_stuck") == 0
    PaymentEvent.objects.create(idempotency_key="k", event_type="payment.captured")
    assert _metric("avn_payment_events_stuck") == 0  # only just arrived
    PaymentEvent.objects.update(created_at=timezone.now() - timedelta(minutes=20))
    assert _metric("avn_payment_events_stuck") == 1


@pytest.mark.django_db
def test_paid_orders_without_an_invoice_are_reported() -> None:
    _, payment = _unpaid()
    assert _metric("avn_paid_orders_without_invoice") == 0
    Payment.objects.filter(pk=payment.pk).update(
        status=Payment.STATUS_CAPTURED, captured_at=timezone.now() - timedelta(hours=1)
    )
    assert _metric("avn_paid_orders_without_invoice") == 1


@pytest.mark.django_db
def test_reconciliation_mismatches_are_reported() -> None:
    _, payment = _unpaid()
    row = ReconciliationMismatch.objects.create(
        payment=payment, local_status="captured", provider_status="failed",
        local_amount_paise=1, provider_amount_paise=0,
    )
    assert _metric("avn_payment_mismatches_unresolved") == 1
    row.resolved = True
    row.save()
    assert _metric("avn_payment_mismatches_unresolved") == 0


@pytest.mark.django_db
def test_stock_mismatches_are_reported_after_the_daily_check() -> None:
    _paid_order()
    assert _metric("avn_stock_mismatches") is None  # never checked is not the same as fine
    reconcile_stock_task()
    assert _metric("avn_stock_mismatches") == 0
    InventoryLevel.objects.update(quantity_on_hand=99)
    reconcile_stock_task()
    assert _metric("avn_stock_mismatches") == 1
    assert (_metric("avn_stock_check_timestamp_seconds") or 0) > 1_700_000_000


@pytest.mark.django_db
def test_a_stopped_worker_shows_in_the_age_of_waiting_events() -> None:
    assert _metric("avn_domain_event_oldest_waiting_seconds") == 0
    DomainEvent.objects.create(
        event_type="order.paid", aggregate_type="o", aggregate_id="1",
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    assert (_metric("avn_domain_event_oldest_waiting_seconds") or 0) >= 3600


def _alerts() -> list[dict[str, Any]]:
    path = ROOT / "infrastructure" / "observability" / "prometheus-alerts.yml"
    if not path.exists():
        pytest.skip("infrastructure/ is not next to the backend here")
    groups = yaml.safe_load(path.read_text(encoding="utf-8"))["groups"]
    return [rule for group in groups for rule in group["rules"]]


@pytest.mark.django_db
def test_every_alert_uses_a_metric_that_exists() -> None:
    reconcile_stock_task()
    body = _client().get("/metrics", HTTP_AUTHORIZATION=f"Bearer {TOKEN}").content.decode()
    exposed = set(re.findall(r"^(avn_\w+)", body, re.M))
    used = {name for rule in _alerts() for name in re.findall(r"avn_\w+", rule["expr"])}
    assert used - exposed == set()


def test_there_is_an_alert_for_each_failure_the_owner_asked_for() -> None:
    names = {rule["alert"] for rule in _alerts()}
    assert {
        "BackendReadinessDown", "PaymentFailureSpike", "PaymentProviderErrors", "WebhooksRejected",
        "PaymentWebhooksStuck", "CeleryQueueBacklog", "WorkerStopped", "ServerErrors",
        "StockMismatch", "StockCheckNotRunning", "PaymentMismatch", "PaidOrderWithoutInvoice",
    } <= names
    assert all(rule["annotations"].get("action") for rule in _alerts())


def test_the_public_proxy_does_not_serve_metrics() -> None:
    conf = ROOT / "infrastructure" / "nginx" / "default.conf"
    if not conf.exists():
        pytest.skip("infrastructure/ is not next to the backend here")
    block = re.search(r"location = /metrics \{([^}]*)\}", conf.read_text(encoding="utf-8"))
    assert block and "return 404" in block.group(1)
    assert "backend_app/metrics" not in conf.read_text(encoding="utf-8")


# --- Sentry ---


@pytest.mark.django_db
def test_sentry_receives_errors_without_personal_data(monkeypatch: Any) -> None:
    """The package was not installed, and production.py skipped it without a word."""
    import sentry_sdk

    from config.sentry import init_sentry

    sent: list[Any] = []

    class Transport(sentry_sdk.transport.Transport):
        def capture_envelope(self, envelope: Any) -> None:
            sent.extend(item.payload.json for item in envelope.items if item.payload.json)

    def broken(view: Any, request: Any) -> None:
        customer_email = request.data["email"]
        raise ValueError(f"boom {len(customer_email)}")

    monkeypatch.setattr("rest_framework.views.APIView.check_permissions", broken)
    body = json.dumps({"email": EMAIL, "line1": STREET}).encode()
    request = RequestFactory().post(
        f"/api/v1/payments/verify/?token={SECRET}",
        data=body,
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Bearer {SECRET}",
        HTTP_COOKIE=f"sessionid={SECRET}",
    )
    request.environ["wsgi.input"] = io.BytesIO(body)
    status: list[str] = []

    def start(line: str, headers: Any, exc_info: Any = None) -> Any:
        status.append(line)

    request_started.disconnect(close_old_connections)  # it would close the test's connection
    try:
        init_sentry(
            "https://public@sentry.invalid/1", transport=Transport, traces_sample_rate=1.0
        )
        # The real entry point: Sentry adds the request's details there, not in the test client.
        list(WSGIHandler()(request.environ, start))
        sentry_sdk.flush()
    finally:
        request_started.connect(close_old_connections)
        sentry_sdk.get_client().close()
        sentry_sdk.get_global_scope().set_client(None)
    assert status[0].startswith("500")
    errors = [event for event in sent if event.get("exception")]
    assert errors and errors[0]["exception"]["values"][-1]["type"] == "ValueError"
    assert "/api/v1/payments/verify/" in json.dumps(errors)  # enough to find the cause
    everything = json.dumps(sent)
    for private in (EMAIL, STREET, SECRET):
        assert private not in everything


def test_an_alarm_in_the_log_reaches_sentry() -> None:
    """Payment outage of 2026-12-30: the alarm was in the log, but Sentry never got it."""
    import sentry_sdk

    from common import alarms
    from config.sentry import init_sentry

    sent: list[Any] = []

    class Transport(sentry_sdk.transport.Transport):
        def capture_envelope(self, envelope: Any) -> None:
            sent.extend((item.type, item.payload.json) for item in envelope.items)

    cache.clear()
    try:
        init_sentry("https://public@sentry.invalid/1", transport=Transport, traces_sample_rate=0)
        alarms.payment_provider_failed(TimeoutError("slow"))
        alarms.payment_provider_failed(TimeoutError("slow"))  # once an hour is enough
        try:
            raise ValueError(f"{EMAIL} was refused")
        except ValueError:
            logging.getLogger("accounts.services").exception("No email to %s", EMAIL)
        logging.getLogger("common.views").error("Readiness database check failed")
        logging.getLogger("shipping.services").warning("An ordinary line")
        logging.getLogger("celery.app.trace").info("An ordinary line")
        sentry_sdk.flush()
    finally:
        sentry_sdk.get_client().close()
        sentry_sdk.get_global_scope().set_client(None)
        cache.clear()

    events = [content for kind, content in sent if kind == "event"]
    assert [event["logentry"]["formatted"] for event in events] == [
        "Customers cannot pay: Razorpay does not answer",
        "No email to <email>",
    ]
    assert {event["level"] for event in events} == {"error"}
    assert EMAIL not in json.dumps(events)
    assert not [kind for kind, _ in sent if kind == "log"]
