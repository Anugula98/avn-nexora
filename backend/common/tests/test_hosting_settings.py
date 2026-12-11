"""Settings needed to run on Render with a Neon database (staging, F4 follow-up).

Each test failed before the matching settings change.
"""

from __future__ import annotations

import importlib

from django.test import override_settings

import config.settings.base as base
from common.checks import check_malware_scanning
from config.settings.base import allowed_hosts, database_config

NEON_POOLED = "postgres://u:p@ep-cool-name-123456-pooler.ap-southeast-1.aws.neon.tech/avn?sslmode=require"
NEON_DIRECT = "postgres://u:p@ep-cool-name-123456.ap-southeast-1.aws.neon.tech/avn?sslmode=require"


# Neon's pooled endpoint is PgBouncer in transaction mode; Django's server-side cursors
# (QuerySet.iterator()) do not survive it, so they must be disabled for that host only.
def test_pooled_neon_connection_disables_server_side_cursors():
    assert database_config({"DATABASE_URL": NEON_POOLED})["DISABLE_SERVER_SIDE_CURSORS"] is True


def test_direct_connection_keeps_server_side_cursors():
    assert not database_config({"DATABASE_URL": NEON_DIRECT}).get("DISABLE_SERVER_SIDE_CURSORS")


def test_sslmode_from_the_url_is_kept():
    assert database_config({"DATABASE_URL": NEON_POOLED})["OPTIONS"]["sslmode"] == "require"


def test_connection_age_can_be_tuned():
    config = database_config({"DATABASE_URL": NEON_POOLED, "DB_CONN_MAX_AGE": "300"})
    assert config["CONN_MAX_AGE"] == 300


# Render sets RENDER_EXTERNAL_HOSTNAME to the service's public host name (x.onrender.com).
def test_render_host_name_is_allowed():
    env = {"DJANGO_ALLOWED_HOSTS": "example.in", "RENDER_EXTERNAL_HOSTNAME": "avn.onrender.com"}
    hosts = allowed_hosts(env)
    assert hosts == ["example.in", "avn.onrender.com"]


def test_allowed_hosts_default_is_unchanged():
    assert allowed_hosts({}) == ["localhost", "127.0.0.1"]


# Production must not accept unscanned uploads by accident: CLAMAV_ENABLED unset used to make
# every upload "clean" (printing/scanner.py) with no warning.
@override_settings(REQUIRE_MALWARE_SCAN=True, CLAMAV_ENABLED=False, ALLOW_UNSCANNED_UPLOADS=False)
def test_production_without_clamav_is_an_error():
    errors = check_malware_scanning(None)
    assert [e.id for e in errors] == ["avn.E001"]


@override_settings(REQUIRE_MALWARE_SCAN=True, CLAMAV_ENABLED=False, ALLOW_UNSCANNED_UPLOADS=True)
def test_explicit_opt_out_is_a_warning_not_an_error():
    assert [e.id for e in check_malware_scanning(None)] == ["avn.W001"]


@override_settings(REQUIRE_MALWARE_SCAN=True, CLAMAV_ENABLED=True)
def test_production_with_clamav_passes():
    assert check_malware_scanning(None) == []


# Staging has no mail provider yet: EMAIL_BACKEND lets it log mails instead of sending them.
def test_production_email_backend_can_be_overridden(monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", "x" * 60)
    monkeypatch.setenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
    import config.settings.production as production

    try:
        assert importlib.reload(production).EMAIL_BACKEND.endswith("console.EmailBackend")
        monkeypatch.delenv("EMAIL_BACKEND")
        assert importlib.reload(production).EMAIL_BACKEND.endswith("smtp.EmailBackend")
    finally:
        importlib.reload(base)
