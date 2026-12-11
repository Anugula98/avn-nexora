"""SUPPORT_INBOUND_WEBHOOK_SECRET must come from the environment.

The inbound-email webhook read settings.SUPPORT_INBOUND_WEBHOOK_SECRET, but no settings file
defined it, so the documented environment variable had no effect and the webhook refused every
mail provider (F4 documentation check).
"""

from __future__ import annotations

import importlib

import config.settings.base as base


def test_secret_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("SUPPORT_INBOUND_WEBHOOK_SECRET", "inbound-from-env")
    try:
        reloaded = importlib.reload(base)
        assert reloaded.SUPPORT_INBOUND_WEBHOOK_SECRET == "inbound-from-env"
    finally:
        monkeypatch.delenv("SUPPORT_INBOUND_WEBHOOK_SECRET")
        importlib.reload(base)
