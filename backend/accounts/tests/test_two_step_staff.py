"""A password alone opens neither the Django admin, nor Wagtail, nor the staff API."""

from __future__ import annotations

import re
from typing import Any

import pyotp
import pytest
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.test import Client

from accounts import services
from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ensure_rbac_groups
from audit.models import AuditLog

pytestmark = pytest.mark.django_db
PASSWORD = "StrongPassword!2026"
STEP = 60_000_000
PAGE = "/admin/two-step/"
STAFF_API = "/api/v1/admin/users/"
LOGIN_PAGES = ["/admin/login/", "/cms-admin/login/"]


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    cache.clear()  # login attempts are rate limited
    now = [STEP]
    monkeypatch.setattr(services, "_current_totp_step", lambda: now[0])
    return now


def make_user(email: str = "boss@example.com", *, mfa: bool = True, **extra: Any) -> User:
    extra.setdefault("is_superuser", True)
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        is_email_verified=True,
        mfa_enabled=mfa,
        mfa_secret=pyotp.random_base32() if mfa else "",
        is_staff=extra.pop("is_staff", True),
        **extra,
    )


def code(secret: str, step: int = STEP) -> str:
    return pyotp.TOTP(secret).generate_otp(step)


def password_login(user: User, page: str = "/admin/login/") -> Client:
    client = Client()
    assert client.post(page, {"username": user.email, "password": PASSWORD}).status_code == 302
    return client


def shown_secret(client: Client) -> str:
    match = re.search(r">([A-Z2-7]{32})</code>", client.get(PAGE).content.decode())
    assert match
    return match[1]


@pytest.mark.parametrize("page", LOGIN_PAGES)
def test_a_password_alone_opens_nothing(page: str) -> None:
    client = password_login(make_user(), page)
    for url in ("/admin/", "/admin/accounts/user/", "/cms-admin/", "/cms-admin/account/"):
        response = client.get(url)
        assert response.status_code == 302, url
        assert response["Location"].startswith(PAGE), url
    assert client.post("/admin/accounts/user/add/", {})["Location"].startswith(PAGE)
    assert client.get(STAFF_API).status_code == 403
    assert client.post("/api/v1/auth/mfa/setup/").status_code == 403


@pytest.mark.parametrize("page", LOGIN_PAGES)
def test_the_code_opens_everything_and_returns_to_the_page(page: str) -> None:
    user = make_user()
    client = password_login(user, page)
    before = client.session.session_key
    response = client.post(PAGE, {"code": code(user.mfa_secret), "next": "/admin/orders/"})
    assert response["Location"] == "/admin/orders/"
    assert client.session.session_key != before
    for url in ("/admin/", "/cms-admin/", STAFF_API):
        assert client.get(url).status_code == 200, url
    assert AuditLog.objects.filter(action="login", object_id=str(user.pk)).count() == 1


def test_a_wrong_or_used_code_is_refused_and_recorded(clock: list[int]) -> None:
    user = make_user()
    used = code(user.mfa_secret)
    password_login(user).post(PAGE, {"code": used})
    client = password_login(user)
    response = client.post(PAGE, {"code": used})
    assert response.status_code == 400
    assert b"works once" in response.content
    assert client.get("/admin/").status_code == 302
    assert AuditLog.objects.filter(action="login_failed", object_id=str(user.pk)).count() == 1


def test_guessing_codes_is_rate_limited() -> None:
    user = make_user()
    client = password_login(user)
    for _ in range(5):
        client.post(PAGE, {"code": "abcdef"})
    response = client.post(PAGE, {"code": code(user.mfa_secret)})
    assert b"Too many attempts" in response.content


def test_first_login_sets_two_step_login_up() -> None:
    user = make_user(mfa=False)
    client = password_login(user)
    assert client.get("/admin/")["Location"].startswith(PAGE)
    secret = shown_secret(client)
    assert client.post(PAGE, {"code": "abcdef"}).status_code == 400
    user.refresh_from_db()
    assert (user.mfa_enabled, user.mfa_secret) == (False, "")
    assert shown_secret(client) == secret  # a typing mistake does not change the key
    assert shown_secret(password_login(user)) != secret  # another session never sees it
    assert client.post(PAGE, {"code": code(secret)}).status_code == 302
    user.refresh_from_db()
    assert (user.mfa_enabled, user.mfa_secret) == (True, secret)
    assert client.get("/admin/").status_code == 200


def test_a_second_open_setup_page_cannot_replace_the_secret() -> None:
    user = make_user(mfa=False)
    first, second = password_login(user), password_login(user)
    kept, late = shown_secret(first), shown_secret(second)
    first.post(PAGE, {"code": code(kept)})
    second.post(PAGE, {"code": code(late)})
    with pytest.raises(services.ValidationError, match="just now"):
        services.finish_two_step_login(user=user, code=code(late), new_secret=late)
    user.refresh_from_db()
    assert user.mfa_secret == kept
    assert second.get("/admin/").status_code == 302


def test_staff_role_without_staff_status_cannot_use_the_wagtail_page_as_a_way_in() -> None:
    ensure_rbac_groups()
    user = make_user(is_superuser=False, is_staff=False)
    user.groups.add(Group.objects.get(name=ROLE_FINANCE))
    client = password_login(user, "/cms-admin/login/")
    assert client.get("/api/v1/admin/payments/reconciliation/").status_code == 403


def test_customer_with_two_step_login_cannot_skip_it_on_the_wagtail_page() -> None:
    user = make_user(is_superuser=False, is_staff=False)
    assert password_login(user, "/cms-admin/login/").get("/api/v1/auth/me/").status_code == 403


def test_a_session_from_before_this_check_is_asked_for_the_code() -> None:
    user = make_user()
    client = password_login(user)
    session = client.session
    del session["two_step"]
    session.save()
    assert client.get("/admin/")["Location"].startswith(PAGE)
    assert client.get(STAFF_API).status_code == 403


def test_the_shop_login_with_its_code_also_opens_the_admin() -> None:
    user = make_user()
    client = Client()
    body = {"email": user.email, "password": PASSWORD, "totp_code": code(user.mfa_secret)}
    response = client.post("/api/v1/auth/login/", body, content_type="application/json")
    assert response.status_code == 200
    assert client.get("/admin/").status_code == 200


def test_staff_without_a_role_that_needs_it_log_in_as_before() -> None:
    client = password_login(make_user(mfa=False, is_superuser=False))
    assert client.get("/admin/").status_code == 200


@pytest.mark.parametrize("target", ["https://evil.example/", "//evil.example/", "javascript:1"])
def test_the_code_page_never_leads_to_another_site(target: str) -> None:
    user = make_user()
    response = password_login(user).post(PAGE, {"code": code(user.mfa_secret), "next": target})
    assert response["Location"] == "/admin/"


def test_sign_out_and_direct_visits() -> None:
    assert Client().get(PAGE)["Location"].startswith("/admin/login/")
    client = password_login(make_user())
    assert client.post(PAGE, {"sign_out": "1"})["Location"] == "/admin/login/"
    assert "_auth_user_id" not in client.session


def test_an_open_session_cannot_replace_the_secret() -> None:
    user = make_user()
    client = Client()
    client.force_login(user)
    response = client.post("/api/v1/auth/mfa/setup/")
    assert response.status_code == 400
    secret = user.mfa_secret
    user.refresh_from_db()
    assert user.mfa_secret == secret


def test_only_superusers_can_turn_it_off_for_others() -> None:
    from django.contrib import admin
    from django.test import RequestFactory

    request = RequestFactory().get("/")
    request.user = make_user(is_superuser=False)
    assert "mfa_enabled" in admin.site.get_model_admin(User).get_readonly_fields(request)


def test_reset_command_lets_someone_start_again() -> None:
    user = make_user()
    call_command("reset_two_step", user.email.upper())
    assert shown_secret(password_login(user)) != user.mfa_secret
    assert AuditLog.objects.filter(actor_email="reset_two_step command").count() == 1
    with pytest.raises(CommandError):
        call_command("reset_two_step", "nobody@example.com")


def test_public_pages_do_not_open_the_session() -> None:
    assert "Cookie" not in Client().get("/healthz").get("Vary", "")
