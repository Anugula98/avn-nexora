"""A payment outage or a wrong key reaches a person; one odd payment stops no check (PROD-009)."""

from __future__ import annotations

import io
import urllib.error
from email.message import Message
from typing import Any

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from common.testing import make_order
from integrations.payment import FakePaymentProvider, ProviderPaymentStatus
from orders.models import Order
from payments.models import Payment, ReconciliationMismatch
from payments.services import initiate_payment, reconcile_payments
from payments.tasks import reconcile_payments_task

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clean() -> Any:
    cache.clear()
    yield
    cache.clear()


def http(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://api", code, "no", Message(), io.BytesIO(b"{}"))


def captured(payment_id: str) -> Payment:
    payment = initiate_payment(order=make_order(status=Order.STATUS_PENDING_PAYMENT))
    Payment.objects.filter(pk=payment.pk).update(
        status=Payment.STATUS_CAPTURED, provider_payment_id=payment_id
    )
    payment.refresh_from_db()
    return payment


def pay() -> int:
    order = make_order(status=Order.STATUS_PENDING_PAYMENT)
    return APIClient().post(
        f"/api/v1/payments/orders/{order.order_number}/initiate/",
        {"email": order.customer_email}, format="json",
    ).status_code


@pytest.mark.parametrize(
    ("error", "words"),
    [
        (TimeoutError("slow"), "does not answer"),
        (urllib.error.URLError("no network"), "does not answer"),
        (http(502), "does not answer"),
        (http(401), "refuses the shop's keys (HTTP 401)"),
        (http(400), "refuses the request (HTTP 400)"),
    ],
)
def test_a_payment_that_cannot_start_is_reported_once_an_hour(
    monkeypatch: Any, caplog: Any, error: OSError, words: str
) -> None:
    def fail(*args: Any, **kwargs: Any) -> None:
        raise error

    monkeypatch.setattr(FakePaymentProvider, "create_order", fail)
    assert [pay(), pay()] == [503, 503]
    reports = [r.getMessage() for r in caplog.records if r.name == "common.alarms"]
    assert len(reports) == 1
    assert words in reports[0]
    assert "@" not in reports[0]


def test_missing_keys_are_reported(settings: Any, monkeypatch: Any, caplog: Any) -> None:
    settings.REQUIRE_RAZORPAY = True
    monkeypatch.delenv("RAZORPAY_KEY_ID", raising=False)
    assert pay() == 503
    assert "the Razorpay keys are missing" in caplog.text


def test_only_several_refused_webhooks_are_reported(caplog: Any) -> None:
    def send() -> None:
        APIClient().post(
            "/api/v1/payments/webhook/", {}, format="json", HTTP_X_RAZORPAY_SIGNATURE="wrong"
        )

    send()
    send()
    assert "check the webhook secret" not in caplog.text
    for _ in range(4):
        send()
    assert caplog.text.count("Several payment webhooks were refused") == 1


class Remote(FakePaymentProvider):
    def __init__(self, answers: dict[str, Any]) -> None:
        super().__init__()
        self.answers = answers

    def fetch_payment(self, provider_payment_id: str) -> ProviderPaymentStatus:
        answer = self.answers[provider_payment_id]
        if isinstance(answer, Exception):
            raise answer
        return ProviderPaymentStatus(provider_payment_id, *answer)


def test_an_unknown_payment_is_flagged_once_and_the_others_are_still_checked() -> None:
    captured("pay_from_test_keys")
    wrong = captured("pay_wrong_amount")
    remote = Remote({"pay_from_test_keys": http(400), "pay_wrong_amount": ("captured", 1)})
    assert reconcile_payments(provider=remote) == 2
    assert ReconciliationMismatch.objects.filter(payment=wrong).count() == 1
    ReconciliationMismatch.objects.update(resolved=True)
    assert reconcile_payments(provider=remote) == 0  # staff settled them: not again every night


def test_refused_keys_stop_the_check_without_flagging_good_payments() -> None:
    captured("pay_good")
    with pytest.raises(urllib.error.HTTPError):
        reconcile_payments(provider=Remote({"pay_good": http(401)}))
    assert not ReconciliationMismatch.objects.exists()


def test_an_open_difference_is_reported(monkeypatch: Any, caplog: Any) -> None:
    captured("pay_x")
    remote = Remote({"pay_x": ("failed", 0)})
    monkeypatch.setattr("payments.services.get_payment_provider", lambda: remote)
    assert reconcile_payments_task() == 1
    assert "differs from Razorpay" in caplog.text
