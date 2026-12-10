"""F1 scope decision: API surfaces with no consumer are hidden behind feature flags.

* ``media_master_api`` - the 16 media_master HTTP endpoints (public resolve, customer upload,
  admin library). No mounted frontend page calls them; the Django admin screens stay available.
* ``fx_exchange_rates_api`` - the exchange-rate admin endpoint. No price calculation reads
  CurrencyExchangeRate, so editing rates through the API has no effect today.

Both default to off. A hidden endpoint answers 404, the same as a route that does not exist.
"""

from __future__ import annotations

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.models import User
from common.flags import is_enabled, set_flag

pytestmark = pytest.mark.django_db

MEDIA_URLS = [
    "/api/v1/media/transformations/",
    "/api/v1/admin/media/assets/",
    "/api/v1/admin/media/folders/",
]
FX_URL = "/api/v1/admin/pricing/exchange-rates/"


@pytest.fixture(autouse=True)
def _fresh_flag_cache() -> None:
    # Flag values are cached for 5 minutes and outlive each test's DB rollback.
    cache.clear()


def _admin_client() -> APIClient:
    admin = User.objects.create_superuser(
        email="f1-flags-admin@demo.avnnexora.invalid", password="f1-test-only-Pass-9x"
    )
    client = APIClient()
    client.force_authenticate(user=admin)
    return client


def test_scope_flags_are_seeded_off() -> None:
    assert is_enabled("media_master_api") is False
    assert is_enabled("fx_exchange_rates_api") is False


@pytest.mark.parametrize("url", MEDIA_URLS)
def test_media_master_api_is_hidden_when_flag_off(url: str) -> None:
    assert _admin_client().get(url).status_code == 404


@pytest.mark.parametrize("url", MEDIA_URLS)
def test_media_master_api_works_when_flag_on(url: str) -> None:
    set_flag("media_master_api", True)
    assert _admin_client().get(url).status_code == 200


def test_media_customer_upload_hidden_for_signed_in_customer_when_off() -> None:
    cust = User.objects.create_user(
        email="f1-flags-cust@demo.avnnexora.invalid", password="f1-test-only-Pass-9x"
    )
    client = APIClient()
    client.force_authenticate(user=cust)
    assert client.post("/api/v1/media/customer-upload/").status_code == 404


def test_fx_exchange_rate_api_follows_flag() -> None:
    client = _admin_client()
    assert client.get(FX_URL).status_code == 404
    set_flag("fx_exchange_rates_api", True)
    assert client.get(FX_URL).status_code == 200
