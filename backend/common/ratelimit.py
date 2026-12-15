from __future__ import annotations

from ipaddress import IPv6Address, ip_address

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest
from django.utils.crypto import constant_time_compare
from rest_framework.request import Request


def _address(value: str) -> str | None:
    """The address in one fixed spelling, or None if it is not an address."""
    try:
        address = ip_address(value.strip())
    except ValueError:
        return None
    if isinstance(address, IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return str(address)


def get_client_ip(request: Request | HttpRequest) -> str:
    """The visitor's address, from a source the visitor cannot write (docs/SECURITY.md).

    1. The shop says who its visitor is, and proves with SHOP_PROXY_SECRET that it is the shop.
    2. CLIENT_IP_HEADER, the header our own proxy sets. In a list only the last value counts:
       proxies add at the end, and everything before it may come from the visitor.
    3. The connection itself. Behind a proxy that is the proxy, so all visitors share one limit.
    """
    meta = request.META
    secret = settings.SHOP_PROXY_SECRET
    found = None
    if secret and constant_time_compare(meta.get("HTTP_X_SHOP_PROXY_SECRET", ""), secret):
        found = _address(meta.get("HTTP_X_SHOP_CLIENT_IP", ""))
    if not found and settings.CLIENT_IP_HEADER:
        key = "HTTP_" + settings.CLIENT_IP_HEADER.upper().replace("-", "_")
        found = _address(meta.get(key, "").rsplit(",", 1)[-1])
    return found or str(meta.get("REMOTE_ADDR") or "unknown")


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
