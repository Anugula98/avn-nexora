"""The checkout asks the database little more for a fuller cart (PROD-013)."""

from __future__ import annotations

from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from checkout.tests.test_checkout_under_load import ADDRESS, _variants

pytestmark = pytest.mark.django_db


def _buy(variants: list[Any]) -> tuple[int, int]:
    """Queries for the summary with the total, and for the order."""
    client = APIClient()
    for variant in variants:
        body: dict[str, Any] = {"variant_id": variant.pk, "quantity": 1}
        assert client.post("/api/v1/cart/items/", body, format="json").status_code == 200
    body = {"customer_email": "buyer@avnnexora.in", "address": ADDRESS}
    with CaptureQueriesContext(connection) as summary:
        session = client.post("/api/v1/checkout/sessions/", body, format="json")
    assert session.status_code == 201, session.content
    confirm = f"/api/v1/checkout/sessions/{session.json()['session_token']}/confirm/"
    with CaptureQueriesContext(connection) as order:
        answer = client.post(confirm, {}, format="json")
    assert answer.status_code == 200, answer.content
    assert len(answer.json()["order"]["lines"]) == len(variants)
    return len(summary), len(order)


def test_five_products_instead_of_one() -> None:
    variants = _variants(7, stock=5)
    _buy(variants[:1])  # fills the caches
    summary, order = _buy(variants[1:2])
    summary_of_five, order_of_five = _buy(variants[2:])
    assert summary_of_five == summary
    # Each product is an order line of its own, and its stock is locked, taken and written down.
    assert order_of_five - order <= 4 * 12
