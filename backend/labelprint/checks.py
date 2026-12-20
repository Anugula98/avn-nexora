"""Warn when label printing is switched on but print orders cannot be signed.

Tagged ``database`` because the ``label_management`` flag is stored there: ``migrate`` runs it,
and every deployment migrates before it starts the server.
By hand: ``python manage.py check --database default``.
"""

from __future__ import annotations

from typing import Any

from django.core.checks import Tags, Warning, register
from django.db import DatabaseError, transaction

from common.services import is_enabled
from labelprint.security import SigningNotConfiguredError, signing_key


def signing_problem() -> str:
    """Why print orders cannot be signed, or "" when the key is usable."""
    try:
        signing_key()
    except SigningNotConfiguredError as exc:
        return str(exc)
    return ""


@register(Tags.database)
def check_label_signing_key(
    app_configs: Any, databases: Any = None, **kwargs: Any
) -> list[Warning]:
    if not databases or "default" not in databases:
        return []
    try:
        with transaction.atomic():
            enabled = is_enabled("label_management")
    except DatabaseError:  # before the first migration there is no table yet
        return []
    problem = signing_problem() if enabled else ""
    if not problem:
        return []
    return [
        Warning(
            f"Label printing is on, but print orders cannot be signed. {problem} Staff can still "
            "design and download labels, but every thermal print order is refused.",
            hint="Run `python manage.py make_label_signing_key`, store the output as the secret "
            "LABEL_JOB_SIGNING_KEY and restart (docs/11-devops/ENVIRONMENT_CONFIGURATION.md).",
            id="avn.W007",
        )
    ]
