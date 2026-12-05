import json
import logging
from unittest.mock import patch

import pytest
from django.db import OperationalError
from django.test import Client

from common.flags import is_enabled, list_flags, set_flag
from common.logging import JsonFormatter

pytestmark = pytest.mark.django_db


def test_healthz_returns_ok(client: Client) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_returns_ok_when_dependencies_healthy(client: Client) -> None:
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readyz_returns_503_when_database_down(client: Client) -> None:
    with patch("common.views.connections") as mock_connections:
        mock_connections.__getitem__.return_value.cursor.side_effect = OperationalError("DB down")
        response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"
    assert "error:" in response.json()["checks"]["database"]


def test_seeded_feature_flags_are_all_disabled() -> None:
    expected = {
        "slicer_auto_quote",
        "image_to_3d",
        "digital_marketplace",
        "multi_vendor",
        "mfa_required",
    }
    flags = {f["name"]: f["enabled"] for f in list_flags()}
    assert expected.issubset(flags.keys())
    for name in expected:
        assert flags[name] is False
        assert is_enabled(name) is False


def test_set_flag_updates_db_and_cache() -> None:
    set_flag("mfa_required", True)
    assert is_enabled("mfa_required") is True
    set_flag("mfa_required", False)
    assert is_enabled("mfa_required") is False


def test_json_formatter_outputs_valid_json() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="avn.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello %s",
        args=("world",),
        exc_info=None,
    )
    parsed = json.loads(formatter.format(record))
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "avn.test"
    assert parsed["message"] == "hello world"
    assert "timestamp" in parsed
