from __future__ import annotations

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from common import counters

# /readyz answers 503 on purpose, and /metrics is the reader.
NOT_COUNTED = ("/healthz", "/readyz", "/metrics")


class ServerErrorCountMiddleware:
    """Count every 5xx answer for the error-rate alert. Keep it first, so it sees them all."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        if response.status_code >= 500 and request.path not in NOT_COUNTED:
            counters.count(counters.SERVER_ERRORS)
        return response
