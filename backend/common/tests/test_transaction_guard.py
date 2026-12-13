"""Guards for the transaction policy: see common/transactionguard.py and docs/ARCHITECTURE.md."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from django.conf import settings
from django.db import connections, transaction

from common.models import FeatureFlag
from common.transactionguard import (
    find_unguarded_audit_writes,
    find_unguarded_integrity_errors,
    scan_project,
)
from config.settings.base import database_config


def test_codebase_follows_the_transaction_policy() -> None:
    violations = scan_project(Path(settings.BASE_DIR))
    assert not violations, "\n".join(violations)


@pytest.mark.parametrize(
    "error", ["IntegrityError", "db.IntegrityError", "(KeyError, DatabaseError)"]
)
def test_guard_detects_the_reintroduced_webhook_bug(error: str) -> None:
    bad = f"try:\n    Event.objects.create(key=k)\nexcept {error}:\n    pass\n"
    assert len(find_unguarded_integrity_errors(bad)) == 1
    good = (
        "try:\n    with transaction.atomic():\n        Event.objects.create(key=k)\n"
        f"except {error}:\n    pass\n"
    )
    assert find_unguarded_integrity_errors(good) == []


def test_guard_detects_the_bug_in_the_real_webhook_code() -> None:
    source = (Path(settings.BASE_DIR) / "payments" / "services.py").read_text(encoding="utf-8")
    start = source.index("def record_webhook_event")
    broken = source[:start] + source[start:].replace("with transaction.atomic():", "if True:", 1)
    assert find_unguarded_integrity_errors(source) == []
    assert len(find_unguarded_integrity_errors(broken)) == 1


def test_guard_needs_a_reason_to_allow_an_exception() -> None:
    code = "try:\n    save()\nexcept IntegrityError:  # transaction-ok:{}\n    pass\n"
    assert len(find_unguarded_integrity_errors(code.format(""))) == 1
    assert find_unguarded_integrity_errors(code.format(" save() has its own savepoint")) == []


def test_guard_detects_an_audit_row_outside_a_transaction() -> None:
    body = "def change(x):\n    x.save()\n    record_audit_event(action='update')\n"
    assert len(find_unguarded_audit_writes(body)) == 1
    assert find_unguarded_audit_writes("@transaction.atomic\n" + body) == []


def test_every_environment_uses_the_same_transaction_mode() -> None:
    """Requests run in autocommit everywhere; tests may opt in to the other mode."""
    for environ in ({"DATABASE_URL": "postgres://u:p@db/avn"}, {"POSTGRES_DB": "avn"}):
        assert database_config(environ)["ATOMIC_REQUESTS"] is False
    for path in (Path(settings.BASE_DIR) / "config" / "settings").glob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert not re.search(r"""ATOMIC_REQUESTS["'\]]*\s*[:=]\s*True""", source), path.name
    wanted = os.environ.get("TEST_ATOMIC_REQUESTS") == "1"
    assert connections.settings["default"]["ATOMIC_REQUESTS"] is wanted


@pytest.mark.django_db
def test_a_bad_csv_row_does_not_break_the_rows_after_it() -> None:
    """The import catches each row's error, so each row needs its own savepoint."""
    from django.contrib import admin

    FeatureFlag.objects.create(name="taken")
    model_admin = admin.site._registry[FeatureFlag]
    with transaction.atomic():
        imported, errors = model_admin.import_csv_text(  # type: ignore[attr-defined]
            "name,enabled\ntaken,true\nfresh,true\n", None
        )
        assert (imported, len(errors)) == (1, 1)
    assert FeatureFlag.objects.filter(name="fresh").exists()
