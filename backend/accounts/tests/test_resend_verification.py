"""Asking for the verification email again (launch gate L-58).

A customer can sign in only after opening the link in that email, and the link works for 24 hours.
"""

from __future__ import annotations

import re
from smtplib import SMTPServerDisconnected

import pytest
from django.core import mail
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.models import User

pytestmark = pytest.mark.django_db

URL = "/api/v1/auth/verify-email/resend/"
WAITING = "waiting@demo.avnnexora.invalid"
PASSWORD = "A-long-Passw0rd-for-tests"


@pytest.fixture(autouse=True)
def _fresh_limits():
    cache.clear()


@pytest.fixture
def waiting():
    return User.objects.create_user(email=WAITING, password=PASSWORD, is_email_verified=False)


def ask(email, **extra):
    return APIClient(raise_request_exception=False).post(
        URL, {"email": email}, format="json", **extra
    )


def test_a_new_link_is_sent_and_lets_the_customer_in(waiting):
    assert ask(WAITING.upper()).status_code == 200
    assert [message.to for message in mail.outbox] == [[WAITING]]
    token = re.search(r"token=(\S+)", mail.outbox[0].body).group(1)

    client = APIClient()
    client.post("/api/v1/auth/verify-email/", {"token": token}, format="json")
    login = client.post(
        "/api/v1/auth/login/", {"email": WAITING, "password": PASSWORD}, format="json"
    )
    assert login.status_code == 200


# The answer must not tell a stranger who has an account, or who has confirmed it.
def test_everyone_gets_the_same_answer_but_only_waiting_accounts_get_mail(waiting):
    User.objects.create_user(email="done@demo.avnnexora.invalid", is_email_verified=True)
    User.objects.create_user(
        email="closed@demo.avnnexora.invalid", is_email_verified=False, is_active=False
    )
    answers = [
        ask(email)
        for email in (
            WAITING,
            "done@demo.avnnexora.invalid",
            "closed@demo.avnnexora.invalid",
            "nobody@demo.avnnexora.invalid",
        )
    ]
    assert {(answer.status_code, answer.json()["detail"]) for answer in answers} == {
        (200, answers[0].json()["detail"])
    }
    assert [message.to for message in mail.outbox] == [[WAITING]]


def test_a_mail_server_that_is_down_changes_nothing_in_the_answer(waiting, monkeypatch):
    def refuse(*args, **kwargs):
        raise SMTPServerDisconnected("test: mail server is down")

    normal = ask("nobody@demo.avnnexora.invalid").json()
    monkeypatch.setattr("django.core.mail.backends.locmem.EmailBackend.send_messages", refuse)
    answer = ask(WAITING)
    assert (answer.status_code, answer.json()) == (200, normal)


# Otherwise anybody could fill a customer's inbox, also from many computers.
def test_one_address_gets_at_most_three_mails_an_hour(waiting):
    answers = [ask(WAITING, REMOTE_ADDR=f"10.0.0.{n}").status_code for n in range(1, 6)]
    assert answers == [200, 200, 200, 429, 429]
    assert len(mail.outbox) == 3


def test_one_computer_cannot_ask_for_many_addresses():
    answers = [ask(f"a{n}@demo.avnnexora.invalid").status_code for n in range(7)]
    assert answers == [200] * 5 + [429] * 2


# The shop shows the button only for this refusal, so it needs more than a sentence to go by.
def test_sign_in_says_when_the_email_is_not_confirmed(waiting):
    client = APIClient()
    body = {"email": WAITING, "password": PASSWORD}
    refused = client.post("/api/v1/auth/login/", body, format="json")
    assert (refused.status_code, refused.json()["code"]) == (400, "email_not_verified")
    wrong = client.post("/api/v1/auth/login/", {**body, "password": "wrong"}, format="json")
    assert "code" not in wrong.json()
