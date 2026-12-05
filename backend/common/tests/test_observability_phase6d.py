from __future__ import annotations

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from orders.models import Order
from payments.models import Payment


@pytest.mark.django_db
def test_prometheus_metrics_endpoint_reports_real_counts():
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

    res = APIClient().get("/metrics")
    assert res.status_code == 200
    assert "text/plain" in res["Content-Type"]
    body = res.content.decode("utf-8")
    assert "avn_orders_total 1" in body
    assert "avn_payment_failures_total 1" in body
    assert "avn_dead_letter_tasks_total 0" in body
    assert "avn_manufacturing_queue_depth 0" in body
    assert "avn_support_sla_breached_total 0" in body
