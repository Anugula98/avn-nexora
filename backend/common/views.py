from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db import connections, transaction
from django.http import HttpRequest, JsonResponse

logger = logging.getLogger(__name__)


def root_index(request: HttpRequest) -> JsonResponse:
    """Root status endpoint for platform health probes and browser visits."""
    data = {
        "service": "AVN Nexora API",
        "status": "ok",
        "health": "/healthz",
        "ready": "/readyz",
    }
    if settings.API_DOCS_ENABLED:
        data["docs"] = "/api/docs/"
    return JsonResponse(data, status=200)


# Probes run outside the request transaction (ATOMIC_REQUESTS) so that a database outage is
# reported by /readyz as a 503 instead of failing before the view runs.
@transaction.non_atomic_requests
def healthz(request: HttpRequest) -> JsonResponse:
    """Liveness probe: confirms the Django process is up."""
    return JsonResponse({"status": "ok"}, status=200)


@transaction.non_atomic_requests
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
