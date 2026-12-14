from __future__ import annotations

import logging
from typing import Any

from django.db import InterfaceError, OperationalError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler, set_rollback

logger = logging.getLogger(__name__)


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """As DRF's, plus a readable 503 when the database cannot be reached (it was a bare 500)."""
    response = exception_handler(exc, context)
    if response is not None or not isinstance(exc, OperationalError | InterfaceError):
        return response
    request = context.get("request")
    logger.error("Database error in %s", getattr(request, "path", "?"), exc_info=exc)
    try:
        set_rollback()
    except (OperationalError, InterfaceError):
        pass  # the connection is gone, and its transaction with it
    return Response(
        {"detail": "The shop is temporarily unavailable. Please try again in a few minutes."},
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
        headers={"Retry-After": "60"},
    )
