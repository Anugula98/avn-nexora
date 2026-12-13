"""Run a test in both transaction modes (docs/TESTING.md, "Transaction modes")."""

from __future__ import annotations

from typing import Any

from django.db import connections

AUTOCOMMIT = "autocommit"
ATOMIC_REQUESTS = "atomic_requests"
MODES = (AUTOCOMMIT, ATOMIC_REQUESTS)


def set_transaction_mode(monkeypatch: Any, mode: str) -> None:
    """Switch ATOMIC_REQUESTS for one test. Threads share this dict, so they follow it too."""
    monkeypatch.setitem(
        connections.settings["default"], "ATOMIC_REQUESTS", mode == ATOMIC_REQUESTS
    )
