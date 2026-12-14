"""A two-step login code works once (launch gate L-15)."""

from __future__ import annotations

import pyotp
import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts import services
from accounts.models import User
from audit.models import AuditLog

pytestmark = pytest.mark.django_db
PASSWORD = "StrongPassword!2026"
STEP = 60_000_000


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    cache.clear()  # login attempts are rate limited
    now = [STEP]
    monkeypatch.setattr(services, "_current_totp_step", lambda: now[0])
    return now


@pytest.fixture
def user() -> User:
    return User.objects.create_user(
        email="totp@example.com",
        password=PASSWORD,
        is_email_verified=True,
        mfa_enabled=True,
        mfa_secret=pyotp.random_base32(),
    )


def code(user: User, step: int) -> str:
    return pyotp.TOTP(user.mfa_secret).generate_otp(step)


def login(user: User, totp_code: str) -> int:
    return (
        APIClient()
        .post(
            "/api/v1/auth/login/",
            {"email": user.email, "password": PASSWORD, "totp_code": totp_code},
            format="json",
        )
        .status_code
    )


def test_a_used_code_is_refused_and_the_next_one_works(user: User, clock: list[int]) -> None:
    used = code(user, STEP)
    assert login(user, used) == 200
    assert login(user, used) == 400
    assert AuditLog.objects.filter(action="login_failed", object_id=str(user.pk)).count() == 1
    clock[0] += 1
    assert login(user, used) == 400  # still inside the window for clock drift
    assert login(user, code(user, clock[0])) == 200


def test_an_older_code_is_refused_after_a_newer_one(user: User) -> None:
    assert login(user, code(user, STEP + 1)) == 200
    assert login(user, code(user, STEP)) == 400


@pytest.mark.parametrize(("offset", "status"), [(-2, 400), (-1, 200), (1, 200), (2, 400)])
def test_clock_drift_of_one_step_is_still_allowed(user: User, offset: int, status: int) -> None:
    assert login(user, code(user, STEP + offset)) == status


def test_a_wrong_code_does_not_use_up_the_right_one(user: User) -> None:
    right = code(user, STEP)
    wrong = "000000" if right != "000000" else "111111"
    assert login(user, wrong) == 400
    assert login(user, "") == 400
    assert login(user, right) == 200


def test_two_requests_at_once_cannot_both_use_a_code(user: User) -> None:
    first, second = User.objects.get(pk=user.pk), User.objects.get(pk=user.pk)
    assert services.use_totp_code(first, code(user, STEP))
    assert not services.use_totp_code(second, code(user, STEP))  # loaded before the first use


def test_the_code_that_turned_mfa_on_cannot_log_in_or_turn_it_off(
    user: User, clock: list[int]
) -> None:
    services.reset_mfa(user=user)
    services.setup_mfa(user)
    enabling = code(user, STEP)
    services.enable_mfa(user=user, code=enabling)
    assert login(user, enabling) == 400
    with pytest.raises(services.ValidationError, match="works once"):
        services.disable_mfa(user=user, code=enabling)
    clock[0] += 1
    services.disable_mfa(user=user, code=code(user, clock[0]))


def test_a_new_secret_starts_afresh(user: User) -> None:
    assert login(user, code(user, STEP + 1)) == 200
    user.refresh_from_db()
    services.reset_mfa(user=user)
    services.setup_mfa(user)
    assert services.use_totp_code(user, code(user, STEP))
