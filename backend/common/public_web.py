"""Opens a link that staff typed, without ever reaching our own network (SSRF)."""

from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl

from django.core.exceptions import ValidationError

TIMEOUT_SECONDS = 10


def public_address(host: str) -> str:
    """The address of a server on the internet; refuses our own network (SSRF)."""
    try:
        found = {str(info[4][0]) for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError) as exc:
        raise ValidationError("The address of this link was not found.") from exc
    if not found or not all(ipaddress.ip_address(address).is_global for address in found):
        raise ValidationError("This link does not lead to a public website.")
    return sorted(found, key=lambda address: ":" in address)[0]  # IPv4 first


class PinnedConnection(http.client.HTTPSConnection):
    """Connects to the address that was checked, whatever the name leads to a moment later."""

    def __init__(self, host: str, address: str) -> None:
        self._context_ = ssl.create_default_context()
        super().__init__(host, timeout=TIMEOUT_SECONDS, context=self._context_)
        self._address = address

    def connect(self) -> None:
        plain = socket.create_connection((self._address, 443), TIMEOUT_SECONDS)
        self.sock = self._context_.wrap_socket(plain, server_hostname=self.host)
