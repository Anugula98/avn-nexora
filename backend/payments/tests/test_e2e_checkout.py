"""The fake checkout used by the e2e stack exists only under config.settings.e2e."""

from decimal import Decimal

import pytest
from django.test import override_settings
from django.urls import NoReverseMatch, reverse
from rest_framework.test import APIClient, APIRequestFactory

from common.testing import make_order
from integrations.payment import FakePaymentProvider
from payments.e2e import E2ESimulatePaymentView
from payments.models import Payment
from payments.services import checkout_payment_payload, initiate_payment

pytestmark = pytest.mark.django_db(transaction=True)


def _payment() -> Payment:
    return initiate_payment(order=make_order(subtotal="1500.00"), provider=FakePaymentProvider())


def _simulate(outcome: str, provider_order_id: str):
    request = APIRequestFactory().post(
        "/x/", {"provider_order_id": provider_order_id, "outcome": outcome}, format="json"
    )
    return E2ESimulatePaymentView.as_view()(request)


def test_fake_checkout_key_is_never_offered_outside_e2e() -> None:
    assert checkout_payment_payload(_payment(), FakePaymentProvider())["checkout_key"] == ""


@override_settings(E2E=True)
def test_e2e_offers_the_fake_checkout() -> None:
    assert checkout_payment_payload(_payment(), FakePaymentProvider())["checkout_key"] == "fake_e2e"


def test_simulate_endpoint_is_not_routed_outside_e2e() -> None:
    with pytest.raises(NoReverseMatch):
        reverse("payment-e2e-simulate")


def test_simulate_view_refuses_outside_e2e() -> None:
    assert _simulate("success", _payment().provider_order_id).status_code == 404


@override_settings(E2E=True)
def test_simulated_success_passes_real_verification_and_pays_the_order() -> None:
    payment = _payment()
    proof = _simulate("success", payment.provider_order_id).data
    res = APIClient().post("/api/v1/payments/verify/", proof, format="json")
    assert res.status_code == 200, res.data
    payment.refresh_from_db()
    assert payment.status == Payment.STATUS_CAPTURED
    assert payment.amount_inr == Decimal("1500.00")


@override_settings(E2E=True, CELERY_TASK_ALWAYS_EAGER=True)
def test_simulated_failure_marks_payment_failed_and_a_retry_still_pays() -> None:
    payment = _payment()
    assert _simulate("failure", payment.provider_order_id).status_code == 200
    payment.refresh_from_db()
    assert payment.status == Payment.STATUS_FAILED

    proof = _simulate("success", payment.provider_order_id).data
    assert APIClient().post("/api/v1/payments/verify/", proof, format="json").status_code == 200
    payment.refresh_from_db()
    assert payment.status == Payment.STATUS_CAPTURED
