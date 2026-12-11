"""Login must check the CSRF token (found on Render staging, 2026-12-11).

DRF's SessionAuthentication only checks CSRF for requests that are already signed in, so an
anonymous POST to /auth/login/ was accepted without a token. A third-party page could then sign
a visitor into the attacker's account (login CSRF) and collect what they type or upload there.
"""

import pytest
from rest_framework.test import APIClient

from accounts.models import User

pytestmark = pytest.mark.django_db

CREDS = {"email": "csrf-check@example.com", "password": "StrongPassword!2026"}


@pytest.fixture
def user() -> User:
    return User.objects.create_user(**CREDS, is_email_verified=True)


def test_login_without_csrf_token_is_refused(user):
    client = APIClient(enforce_csrf_checks=True)
    res = client.post("/api/v1/auth/login/", CREDS, format="json")
    assert res.status_code == 403
    assert "_auth_user_id" not in client.session


def test_login_with_csrf_token_succeeds(user):
    client = APIClient(enforce_csrf_checks=True)
    csrf_res = client.get("/api/v1/auth/csrf/")
    assert csrf_res.status_code == 200
    assert csrf_res.json()["csrfToken"]
    token = client.cookies["csrftoken"].value
    res = client.post("/api/v1/auth/login/", CREDS, format="json", HTTP_X_CSRFTOKEN=token)
    assert res.status_code == 200
