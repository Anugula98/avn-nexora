"""The list of all API routes is not public in production unless switched on (L-21)."""

import pytest
from django.test import Client, override_settings

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("path", ["/api/docs/", "/api/schema/"])
def test_docs_are_hidden_when_switched_off(path):
    with override_settings(API_DOCS_ENABLED=False):
        assert Client().get(path).status_code == 404
        assert "docs" not in Client().get("/").json()
    with override_settings(API_DOCS_ENABLED=True):
        assert Client().get(path).status_code == 200
        assert Client().get("/").json()["docs"] == "/api/docs/"
