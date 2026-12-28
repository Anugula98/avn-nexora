"""The switch that pauses ordering: customers cannot buy, staff can, paid money still arrives."""

import uuid

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from common.flags import set_flag
from common.models import FeatureFlag

pytestmark = pytest.mark.django_db

SESSIONS = "/api/v1/checkout/sessions/"
GUEST_ROUTES = (
    SESSIONS,
    f"{SESSIONS}some-token/confirm/",
    "/api/v1/payments/orders/AVN-1/initiate/",
)
ACCOUNT_ROUTES = (
    f"/api/v1/quotations/{uuid.uuid4()}/checkout/",
    f"/api/v1/b2b/organisations/{uuid.uuid4()}/purchase-orders/{uuid.uuid4()}/convert/",
)


def _client(*, staff: bool) -> APIClient:
    email = f"{'staff' if staff else 'buyer'}@example.com"
    user = User.objects.create_user(email=email, password="Str0ng-pass-1!", is_staff=staff)
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def paused():
    set_flag("ordering_paused", True)
    yield
    set_flag("ordering_paused", False)  # the cache outlives the test's database


def test_ordering_is_open_from_the_start():
    assert not FeatureFlag.objects.get(name="ordering_paused").enabled
    assert APIClient().get("/api/v1/cart/badges/").json()["ordering_paused"] is False
    assert APIClient().post(SESSIONS, {}, format="json").status_code == 400


@pytest.mark.parametrize("route", GUEST_ROUTES + ACCOUNT_ROUTES)
def test_a_customer_cannot_order_or_pay(paused, route):
    res = _client(staff=False).post(route, {}, format="json")
    assert res.status_code == 503
    assert "paused" in res.json()["detail"]


@pytest.mark.parametrize("route", GUEST_ROUTES)
def test_a_guest_cannot_order_or_pay(paused, route):
    assert APIClient().post(route, {}, format="json").status_code == 503


@pytest.mark.parametrize("route", GUEST_ROUTES + ACCOUNT_ROUTES)
def test_staff_can_still_order(paused, route):
    assert _client(staff=True).post(route, {}, format="json").status_code in (400, 404)


def test_the_shop_is_told_per_visitor(paused):
    badges = "/api/v1/cart/badges/"
    assert APIClient().get(badges).json()["ordering_paused"] is True
    assert _client(staff=False).get(badges).json()["ordering_paused"] is True
    assert _client(staff=True).get(badges).json()["ordering_paused"] is False


@pytest.mark.parametrize("route", ["/api/v1/payments/verify/", "/api/v1/payments/webhook/"])
def test_a_payment_already_made_is_still_accepted(paused, route):
    # Refused for its content (nothing was sent), not because of the pause.
    assert APIClient().post(route, {}, format="json").status_code == 400


def test_saving_the_switch_works_at_once(django_capture_on_commit_callbacks):
    badges = "/api/v1/cart/badges/"
    assert APIClient().get(badges).json()["ordering_paused"] is False
    flag = FeatureFlag.objects.get(name="ordering_paused")
    flag.enabled = True
    with django_capture_on_commit_callbacks(execute=True):
        flag.save()  # as Django admin does
    assert APIClient().get(badges).json()["ordering_paused"] is True
    flag.enabled = False
    with django_capture_on_commit_callbacks(execute=True):
        flag.save()
    assert APIClient().get(badges).json()["ordering_paused"] is False
