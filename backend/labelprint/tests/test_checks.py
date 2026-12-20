"""avn.W007: label printing switched on without a usable signing key."""

from __future__ import annotations

import io

import pytest
from django.core.cache import cache
from django.core.management import call_command

from common.flags import set_flag
from labelprint import security
from labelprint.checks import check_label_signing_key

pytestmark = pytest.mark.django_db


def _ids() -> list[str | None]:
    return [w.id for w in check_label_signing_key(None, databases=["default"])]


@pytest.fixture(autouse=True)
def _clear_flag_cache():
    cache.clear()
    yield
    cache.clear()


def test_no_warning_while_label_printing_is_off(settings) -> None:
    settings.LABEL_JOB_SIGNING_KEY = ""
    set_flag("label_management", False)
    assert _ids() == []


@pytest.mark.parametrize("key", ["", "not-base64!", "c2hvcnQ="])
def test_warns_when_on_and_the_key_is_missing_or_invalid(settings, key) -> None:
    settings.LABEL_JOB_SIGNING_KEY = key
    set_flag("label_management", True)
    warnings = check_label_signing_key(None, databases=["default"])
    assert [w.id for w in warnings] == ["avn.W007"]
    assert "LABEL_JOB_SIGNING_KEY" in warnings[0].msg
    assert "make_label_signing_key" in str(warnings[0].hint)


def test_no_warning_with_a_valid_key(settings) -> None:
    settings.LABEL_JOB_SIGNING_KEY = security.new_signing_seed()
    set_flag("label_management", True)
    assert _ids() == []


def test_only_runs_with_the_database_and_shows_in_manage_py_check(settings) -> None:
    settings.LABEL_JOB_SIGNING_KEY = ""
    set_flag("label_management", True)
    assert check_label_signing_key(None) == []  # plain `check` without --database
    out = io.StringIO()
    call_command("check", database=["default"], stdout=out, stderr=out)
    assert "avn.W007" in out.getvalue()
