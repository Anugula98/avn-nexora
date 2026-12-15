"""Whose address a request counts against (launch gate L-61).

X-Forwarded-For starts with whatever the visitor sent. Its first value used to be taken as the
visitor's address, so a new value per request avoided every limit and put false addresses in the
audit log.

Two routes lead to Django on Render: straight to the API host, and through the shop, which vouches
for its visitor with a shared secret (frontend/src/proxy.ts).
"""

from __future__ import annotations

from typing import Any

import pytest
from django.core.cache import cache
from django.test import RequestFactory, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from audit.models import AuditLog
from common import checks
from common.ratelimit import get_client_ip

SECRET = "shop-and-api-only"  # noqa: S105
ON_RENDER = {"CLIENT_IP_HEADER": "CF-Connecting-IP", "SHOP_PROXY_SECRET": SECRET}
SHOP_SERVER = "198.51.100.10"  # the address Cloudflare reports when the shop calls the API
PROXY = "10.0.0.1"


@pytest.fixture(autouse=True)
def _fresh_counters():
    cache.clear()
    yield
    cache.clear()


def direct(visitor: str, **forged: str) -> dict[str, Any]:
    return {"REMOTE_ADDR": PROXY, "HTTP_CF_CONNECTING_IP": visitor, **forged}


def through_shop(visitor: str, secret: str = SECRET, **forged: str) -> dict[str, Any]:
    return {
        "REMOTE_ADDR": PROXY,
        "HTTP_CF_CONNECTING_IP": SHOP_SERVER,
        "HTTP_X_SHOP_CLIENT_IP": visitor,
        "HTTP_X_SHOP_PROXY_SECRET": secret,
        **forged,
    }


def ip_of(**meta: Any) -> str:
    return get_client_ip(RequestFactory().get("/", **meta))


def ask_for_reset(meta: dict[str, Any]) -> int:
    body = {"email": "nobody@example.com"}
    return APIClient().post("/api/v1/auth/password-reset/", body, format="json", **meta).status_code


def forged(n: int) -> dict[str, str]:
    address = f"203.0.113.{n}"
    return {
        "HTTP_X_FORWARDED_FOR": address,
        "HTTP_X_REAL_IP": address,
        "HTTP_TRUE_CLIENT_IP": address,
        "HTTP_FORWARDED": f"for={address}",
    }


@pytest.mark.django_db
@override_settings(CLIENT_IP_HEADER="", SHOP_PROXY_SECRET="")
def test_forged_headers_do_not_avoid_a_limit_without_any_proxy_setting():
    answers = [ask_for_reset({"REMOTE_ADDR": PROXY, **forged(n)}) for n in range(1, 8)]
    assert answers == [200] * 5 + [429] * 2


@pytest.mark.django_db
@override_settings(**ON_RENDER)
def test_forged_headers_do_not_avoid_a_limit_on_the_api_host():
    answers = [ask_for_reset(direct("192.0.2.1", **forged(n))) for n in range(1, 8)]
    assert answers == [200] * 5 + [429] * 2


@pytest.mark.django_db
@override_settings(**ON_RENDER)
def test_forged_headers_do_not_avoid_a_limit_through_the_shop():
    answers = [ask_for_reset(through_shop("192.0.2.1", **forged(n))) for n in range(1, 8)]
    assert answers == [200] * 5 + [429] * 2


# The API host is public, so anyone can send the shop's headers to it. Only the secret counts.
@pytest.mark.django_db
@pytest.mark.parametrize("secret", ["", "wrong", "wröng"])
@override_settings(**ON_RENDER)
def test_posing_as_the_shop_does_not_avoid_a_limit(secret):
    answers = [
        ask_for_reset(
            {
                **direct("192.0.2.1"),
                "HTTP_X_SHOP_CLIENT_IP": f"203.0.113.{n}",
                "HTTP_X_SHOP_PROXY_SECRET": secret,
            }
        )
        for n in range(1, 8)
    ]
    assert answers == [200] * 5 + [429] * 2


@override_settings(CLIENT_IP_HEADER="CF-Connecting-IP", SHOP_PROXY_SECRET="")
def test_no_secret_configured_means_nobody_is_the_shop():
    assert ip_of(**through_shop("192.0.2.1", secret="")) == SHOP_SERVER


@pytest.mark.django_db
@override_settings(**ON_RENDER)
def test_customers_behind_the_shop_do_not_share_one_limit():
    assert [ask_for_reset(through_shop(f"192.0.2.{n}")) for n in range(1, 11)] == [200] * 10


@pytest.mark.django_db
@override_settings(**ON_RENDER)
def test_the_audit_log_keeps_the_real_address():
    User.objects.create_user(
        email="audit-ip@example.com", password="StrongPassword!2026", is_email_verified=True
    )
    body = {"email": "audit-ip@example.com", "password": "WrongPassword!1"}
    APIClient().post(
        "/api/v1/auth/login/", body, format="json", **through_shop("192.0.2.7", **forged(1))
    )
    assert list(AuditLog.objects.values_list("ip_address", flat=True).distinct()) == ["192.0.2.7"]


# A proxy that adds to a list adds at the end; everything before it can be invented.
@override_settings(CLIENT_IP_HEADER="X-Forwarded-For", SHOP_PROXY_SECRET="")
def test_only_the_last_value_of_a_list_counts():
    assert ip_of(HTTP_X_FORWARDED_FOR="203.0.113.1, 203.0.113.2, 192.0.2.5") == "192.0.2.5"


# The audit log column holds addresses only, and a limit must not be named by free text.
@pytest.mark.parametrize("value", ["", "unknown", "not-an-ip", "192.0.2.1:443", "192.0.2.1,"])
@override_settings(**ON_RENDER)
def test_a_value_that_is_no_address_falls_back_to_the_connection(value):
    assert ip_of(REMOTE_ADDR=PROXY, HTTP_CF_CONNECTING_IP=value) == PROXY


@override_settings(**ON_RENDER)
def test_one_address_has_one_spelling():
    assert ip_of(**direct("2001:DB8:0:0::1")) == "2001:db8::1"
    assert ip_of(**direct("::ffff:192.0.2.1")) == "192.0.2.1"


# Unset, every customer shares one limit: safe, but the sixth sign-up in a minute is refused.
@pytest.mark.parametrize(
    ("header", "secret", "found"),
    [
        ("", "", ["avn.W006"]),
        ("CF-Connecting-IP", "", ["avn.W006"]),
        ("CF-Connecting-IP", SECRET, []),
        ("X-Real-IP", "", []),  # our nginx: the shop does not call the API for its visitors
    ],
)
def test_production_warns_when_customers_would_share_a_limit(header, secret, found):
    with override_settings(
        REQUIRE_CLIENT_IP=True, CLIENT_IP_HEADER=header, SHOP_PROXY_SECRET=secret
    ):
        assert [problem.id for problem in checks.check_client_ip(None)] == found


@override_settings(REQUIRE_CLIENT_IP=False, CLIENT_IP_HEADER="", SHOP_PROXY_SECRET="")
def test_local_settings_are_not_checked():
    assert checks.check_client_ip(None) == []
