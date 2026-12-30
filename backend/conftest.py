"""Project-wide pytest hooks."""

from __future__ import annotations

from typing import Any

import pytest
from django.db import connection
from django.test import Client

# Settings modules such as test_postgres.py match "test_*.py" but are not tests.
collect_ignore_glob = ["config/settings/*"]


@pytest.fixture(autouse=True)
def _force_login_includes_the_login_code(monkeypatch: pytest.MonkeyPatch) -> None:
    """``client.force_login`` means fully signed in. Two-step tests post to the login pages."""
    force_login = Client.force_login

    def with_code(self: Client, user: Any, backend: str | None = None) -> None:
        force_login(self, user, backend)
        session = self.session
        session["two_step"] = "done"
        session.save()

    monkeypatch.setattr(Client, "force_login", with_code)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """On SQLite, skip what it cannot do: row locks, concurrency, and exact money in constraints.

    SQLite keeps decimals as floating point, so a right sum such as 29.97 + 29.97 + 0.00 can
    fail a constraint. PostgreSQL is exact, and runs all of these tests.
    """
    if connection.vendor != "sqlite":
        return
    skip = pytest.mark.skip(reason="Transactional/concurrency test: needs PostgreSQL")
    for item in items:
        marker = item.get_closest_marker("django_db")
        if marker is not None and marker.kwargs.get("transaction"):
            item.add_marker(skip)
        elif item.get_closest_marker("exact_money"):
            item.add_marker(pytest.mark.skip(reason="Exact money in constraints: needs PostgreSQL"))
