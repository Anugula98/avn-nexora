"""Production cookies stay on the shop's own site (PROD-102)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
READ = (
    "from django.conf import settings as s; "
    "print(s.SESSION_COOKIE_SAMESITE, s.CSRF_COOKIE_SAMESITE, s.SESSION_COOKIE_SECURE)"
)


def _production(**extra: str) -> str:
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.production",
        "DJANGO_SECRET_KEY": "x" * 50,
        **extra,
    }
    for name in ("SESSION_COOKIE_SAMESITE", "CSRF_COOKIE_SAMESITE"):
        if name not in extra:
            env.pop(name, None)
    code = f"import django; django.setup(); {READ}"
    out = subprocess.run(  # noqa: S603 - this Python with fixed arguments
        [sys.executable, "-c", code], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr[-2000:]
    return out.stdout.strip().splitlines()[-1]


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        ({}, "Lax Lax True"),
        ({"SESSION_COOKIE_SAMESITE": "None", "CSRF_COOKIE_SAMESITE": "None"}, "None None True"),
    ],
)
def test_production_cookie_rule(extra, expected):
    assert _production(**extra) == expected
