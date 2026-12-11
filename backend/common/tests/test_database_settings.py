"""The database connection must give up quickly when PostgreSQL does not answer.

Without a connect timeout, a database host that is down or unreachable made each connection
attempt wait about two minutes per address (F4 fault drill: one /readyz took 4 min 23 s), so
every gunicorn worker blocked and the site hung instead of failing fast with a 503.
"""

from __future__ import annotations

import pytest

from config.settings.base import database_config


@pytest.mark.parametrize(
    "environ",
    [
        {"DATABASE_URL": "postgres://u:p@db.example:5432/avn"},
        {"POSTGRES_HOST": "db.example", "POSTGRES_DB": "avn"},
    ],
    ids=["DATABASE_URL", "POSTGRES_vars"],
)
def test_database_connections_time_out(environ):
    config = database_config(environ)
    assert config["ENGINE"] == "django.db.backends.postgresql"
    assert 1 <= config["OPTIONS"]["connect_timeout"] <= 10


def test_connect_timeout_can_be_tuned():
    config = database_config({"DATABASE_URL": "postgres://u:p@db/avn", "DB_CONNECT_TIMEOUT": "3"})
    assert config["OPTIONS"]["connect_timeout"] == 3


# The probes must report a database outage, whatever ATOMIC_REQUESTS says. With it on (CI and
# e2e settings), Django opened the connection for the request transaction before the view ran,
# so /readyz raised instead of answering 503 (F4 fault drill).
@pytest.mark.django_db
def test_probes_report_a_database_outage_with_atomic_requests(monkeypatch, settings):
    from django.db import OperationalError, connections
    from rest_framework.test import APIClient

    conn = connections["default"]
    monkeypatch.setitem(conn.settings_dict, "ATOMIC_REQUESTS", True)

    def down(*args, **kwargs):
        raise OperationalError("connection timeout expired")

    monkeypatch.setattr(conn, "ensure_connection", down)
    monkeypatch.setattr(conn, "cursor", down)
    client = APIClient()
    assert client.get("/healthz").status_code == 200
    ready = client.get("/readyz")
    assert ready.status_code == 503
    assert ready.json()["checks"]["database"].startswith("error")
