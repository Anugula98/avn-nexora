"""Project-wide pytest hooks."""

from __future__ import annotations

import pytest
from django.db import connection

# Settings modules such as test_postgres.py match "test_*.py" but are not tests.
collect_ignore_glob = ["config/settings/*"]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """On SQLite, skip tests that commit for real: they check row locks and concurrency."""
    if connection.vendor != "sqlite":
        return
    skip = pytest.mark.skip(reason="Transactional/concurrency test: needs PostgreSQL")
    for item in items:
        marker = item.get_closest_marker("django_db")
        if marker is not None and marker.kwargs.get("transaction"):
            item.add_marker(skip)
