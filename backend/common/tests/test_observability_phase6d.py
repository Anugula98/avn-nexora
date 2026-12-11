from __future__ import annotations

from decimal import Decimal

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from common import metrics
from orders.models import Order
from payments.models import Payment

METRICS_TOKEN = "test-metrics-token"  # noqa: S105


@pytest.mark.django_db
@override_settings(METRICS_TOKEN=METRICS_TOKEN)
def test_prometheus_metrics_endpoint_reports_real_counts(monkeypatch):
    monkeypatch.setattr(metrics, "broker_queue_depths", lambda: {"celery": 0, "analysis": 0})
    order = Order.objects.create(
        customer_email="metrics@example.com",
        subtotal_inr=Decimal("500.00"),
        total_inr=Decimal("500.00"),
    )
    Payment.objects.create(
        order_id=order.pk,
        provider="fake",
        provider_order_id="ord_m_1",
        amount_inr=Decimal("500.00"),
        status=Payment.STATUS_FAILED,
    )

    res = APIClient().get("/metrics", HTTP_AUTHORIZATION=f"Bearer {METRICS_TOKEN}")
    assert res.status_code == 200
    assert "text/plain" in res["Content-Type"]
    body = res.content.decode("utf-8")
    assert "avn_orders_total 1" in body
    assert "avn_payment_failures_total 1" in body
    assert "avn_dead_letter_tasks_total 0" in body
    assert "avn_manufacturing_queue_depth 0" in body
    assert "avn_support_sla_breached_total 0" in body


# /metrics is proxied publicly by Nginx (infrastructure/nginx/default.conf). It used to answer
# anyone, exposing order, payment-failure and support figures. Prometheus scrapes with a token.
@pytest.mark.django_db
@override_settings(METRICS_TOKEN=METRICS_TOKEN)
@pytest.mark.parametrize("header", [None, "Bearer wrong-token", f"Basic {METRICS_TOKEN}"])
def test_metrics_refuse_requests_without_the_scrape_token(header):
    kwargs = {"HTTP_AUTHORIZATION": header} if header else {}
    res = APIClient().get("/metrics", **kwargs)
    assert res.status_code == 401
    assert b"avn_orders_total" not in res.content


@pytest.mark.django_db
@override_settings(METRICS_TOKEN="")
def test_metrics_are_off_when_no_token_is_configured():
    assert APIClient().get("/metrics").status_code == 404


# A stopped worker used to be invisible: nothing reported tasks piling up in the broker.
@pytest.mark.django_db
@override_settings(METRICS_TOKEN=METRICS_TOKEN)
def test_metrics_report_broker_queue_depth(monkeypatch):
    monkeypatch.setattr(metrics, "broker_queue_depths", lambda: {"celery": 42, "analysis": 3})
    res = APIClient().get("/metrics", HTTP_AUTHORIZATION=f"Bearer {METRICS_TOKEN}")
    body = res.content.decode()
    assert 'avn_celery_queue_depth{queue="celery"} 42' in body
    assert 'avn_celery_queue_depth{queue="analysis"} 3' in body
    assert "avn_celery_broker_up 1" in body


@pytest.mark.django_db
@override_settings(METRICS_TOKEN=METRICS_TOKEN)
def test_metrics_report_an_unreachable_broker(monkeypatch):
    monkeypatch.setattr(metrics, "broker_queue_depths", lambda: None)
    res = APIClient().get("/metrics", HTTP_AUTHORIZATION=f"Bearer {METRICS_TOKEN}")
    body = res.content.decode()
    assert "avn_celery_broker_up 0" in body
    assert "avn_celery_queue_depth" not in body


# A payment that failed and then succeeded on retry ends as "captured", so the failure vanished
# from avn_payment_failures_total (F4 fault drill). Failed attempts are counted from the
# gateway's payment.failed events.
@pytest.mark.django_db
@override_settings(METRICS_TOKEN=METRICS_TOKEN)
def test_metrics_count_failed_payment_attempts_even_after_a_retry(monkeypatch):
    from payments.models import PaymentEvent

    monkeypatch.setattr(metrics, "broker_queue_depths", lambda: None)
    PaymentEvent.objects.create(
        idempotency_key="payment.failed:ord_1:pay_1", event_type="payment.failed",
        provider_order_id="ord_1", provider_payment_id="pay_1", processed=True,
    )
    PaymentEvent.objects.create(
        idempotency_key="payment.captured:ord_1:pay_2", event_type="payment.captured",
        provider_order_id="ord_1", provider_payment_id="pay_2", processed=True,
    )
    res = APIClient().get("/metrics", HTTP_AUTHORIZATION=f"Bearer {METRICS_TOKEN}")
    body = res.content.decode()
    assert "avn_payment_failed_attempts_total 1" in body
