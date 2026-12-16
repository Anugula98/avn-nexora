"""Email in production: settings that must be there, and a mail server that does not answer.

A customer can sign in only after opening the link in the first email, so wrong mail settings lock
every new customer out. Nothing used to warn about them.
"""

from __future__ import annotations

import importlib
from smtplib import SMTPServerDisconnected

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

import config.settings.base as base
from accounts.models import User
from common.checks import check_email, check_payment_keys

SMTP = "django.core.mail.backends.smtp.EmailBackend"
CONSOLE = "django.core.mail.backends.console.EmailBackend"
GOOD = {
    "REQUIRE_EMAIL": True,
    "EMAIL_BACKEND": SMTP,
    "EMAIL_HOST": "smtp.example.com",
    "FRONTEND_URL": "https://shop.example.in",
}


def ids(**changes):
    with override_settings(**{**GOOD, **changes}):
        return [problem.id for problem in check_email(None)]


def test_complete_mail_settings_pass():
    assert ids() == []


def test_mail_server_missing_is_an_error():
    assert ids(EMAIL_HOST="") == ["avn.E004"]


# The API and worker read NEXT_PUBLIC_SITE_URL for the links in emails; without it the links in the
# sign-up and password emails open http://localhost on the customer's own device.
@pytest.mark.parametrize("url", ["http://localhost", "http://shop.example.in", ""])
def test_links_that_do_not_open_the_shop_are_an_error(url):
    assert ids(FRONTEND_URL=url) == ["avn.E004"]


def test_staging_that_only_logs_its_mails_gets_a_warning():
    assert ids(EMAIL_BACKEND=CONSOLE, EMAIL_HOST="", FRONTEND_URL="http://localhost") == [
        "avn.W004"
    ]


def test_local_settings_are_not_checked():
    assert ids(REQUIRE_EMAIL=False, EMAIL_HOST="") == []


# Local settings took only EMAIL_BACKEND from .env, so no real mail provider could be tried locally.
def test_local_settings_use_the_mail_server_from_the_environment(monkeypatch):
    values = {
        "EMAIL_BACKEND": SMTP,
        "EMAIL_HOST": "smtp.example.com",
        "EMAIL_PORT": "2525",
        "EMAIL_USE_TLS": "True",
        "EMAIL_HOST_USER": "shop",
        "EMAIL_HOST_PASSWORD": "not-a-real-one",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    import config.settings.development as development

    try:
        development = importlib.reload(development)
        assert {name: str(getattr(development, name)) for name in values} == values
        assert development.EMAIL_TIMEOUT == 10
    finally:
        monkeypatch.undo()
        importlib.reload(development)
        importlib.reload(base)


def test_production_checks_email_and_limits_the_wait(monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", "x" * 60)
    import config.settings.production as production

    try:
        production = importlib.reload(production)
        assert production.REQUIRE_EMAIL is True
        # None, Django's default, waits for ever: a few sign-ups would occupy the whole server.
        assert production.EMAIL_TIMEOUT == 10
    finally:
        importlib.reload(base)


# With test keys a customer "pays" with a published test card and the order is Paid.
@pytest.mark.parametrize(("key", "found"), [("rzp_test_x", ["avn.W005"]), ("rzp_live_x", [])])
def test_razorpay_test_keys_are_reported(monkeypatch, key, found):
    monkeypatch.setenv("RAZORPAY_KEY_ID", key)
    with override_settings(REQUIRE_RAZORPAY=True):
        assert [problem.id for problem in check_payment_keys(None)] == found


@pytest.fixture
def mail_server_down(monkeypatch):
    def refuse(*args, **kwargs):
        raise SMTPServerDisconnected("test: mail server is down")

    monkeypatch.setattr("django.core.mail.backends.locmem.EmailBackend.send_messages", refuse)


NEW_CUSTOMER = {
    "email": "new-customer@demo.avnnexora.invalid",
    "password": "A-long-Passw0rd-for-tests",
    "full_name": "New Customer",
}


# There is no "send the link again", so an account without its email could never be used.
@pytest.mark.django_db
def test_sign_up_without_mail_server_asks_to_try_again_and_keeps_nothing(mail_server_down):
    client = APIClient(raise_request_exception=False)
    response = client.post("/api/v1/auth/register/", NEW_CUSTOMER, format="json")
    assert response.status_code == 503
    assert "try again" in response.json()["detail"].lower()
    assert not User.objects.filter(email=NEW_CUSTOMER["email"]).exists()


# An error only for known addresses would also tell a stranger who has an account.
@pytest.mark.django_db
def test_password_reset_without_mail_server_answers_the_same_for_everyone(mail_server_down):
    User.objects.create_user(email=NEW_CUSTOMER["email"], password=NEW_CUSTOMER["password"])
    client = APIClient(raise_request_exception=False)
    answers = [
        client.post("/api/v1/auth/password-reset/", {"email": email}, format="json")
        for email in (NEW_CUSTOMER["email"], "nobody@demo.avnnexora.invalid")
    ]
    assert answers[0].status_code == answers[1].status_code == 200
    assert answers[0].json() == answers[1].json()
