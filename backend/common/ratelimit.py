from __future__ import annotations

from django.core.cache import cache
from rest_framework.request import Request


def get_client_ip(request: Request) -> str:
    """Extract client IP address from request headers or REMOTE_ADDR."""
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return str(forwarded_for).split(",")[0].strip()
    return str(request.META.get("REMOTE_ADDR", "unknown"))


def is_rate_limited(scope: str, identifier: str, limit: int, window_seconds: int) -> bool:
    """Increment a fixed-window counter in cache and return True if limit is exceeded."""
    key = f"ratelimit:{scope}:{identifier}"
    added = cache.add(key, 1, timeout=window_seconds)
    if added:
        return False
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=window_seconds)
        return False
    if count is None:
        return False
    return int(count) > limit
