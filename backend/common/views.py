from __future__ import annotations

import logging
from typing import Any

from django.core.cache import cache
from django.db import connections
from django.http import HttpRequest, JsonResponse

logger = logging.getLogger(__name__)


def healthz(request: HttpRequest) -> JsonResponse:
    """Liveness probe: confirms the Django process is up."""
    return JsonResponse({"status": "ok"}, status=200)


def readyz(request: HttpRequest) -> JsonResponse:
    """Readiness probe: verifies PostgreSQL and Redis/cache connectivity."""
    checks: dict[str, Any] = {"database": "ok", "cache": "ok"}
    healthy = True

    try:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:
        healthy = False
        checks["database"] = f"error: {type(exc).__name__}"
        logger.error("Readiness database check failed", exc_info=True)

    try:
        cache.set("readyz:ping", "1", timeout=5)
        if cache.get("readyz:ping") != "1":
            raise RuntimeError("Cache readback mismatch")
    except Exception as exc:
        healthy = False
        checks["cache"] = f"error: {type(exc).__name__}"
        logger.error("Readiness cache check failed", exc_info=True)

    status_code = 200 if healthy else 503
    return JsonResponse(
        {"status": "ok" if healthy else "unavailable", "checks": checks},
        status=status_code,
    )
