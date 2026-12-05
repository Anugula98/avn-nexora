from __future__ import annotations

import socket
import struct
from dataclasses import dataclass

from django.conf import settings

EICAR_SIGNATURE = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


class MalwareScanError(RuntimeError):
    """Raised when ClamAV cannot complete a scan."""


@dataclass(frozen=True)
class ScanResult:
    clean: bool
    signature: str = ""


def _scan_via_clamd(payload: bytes, *, host: str, port: int, timeout: int) -> ScanResult:
    """Scan bytes using ClamAV clamd zINSTREAM protocol."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(b"zINSTREAM\0")
            chunk_size = 65536
            for offset in range(0, len(payload), chunk_size):
                chunk = payload[offset : offset + chunk_size]
                sock.sendall(struct.pack(">I", len(chunk)) + chunk)
            sock.sendall(struct.pack(">I", 0))

            chunks: list[bytes] = []
            while True:
                data = sock.recv(4096)
                if not data:
                    break
                chunks.append(data)
                if b"\0" in data:
                    break
    except OSError as exc:
        raise MalwareScanError(f"ClamAV scan failed: {exc}") from exc

    response = b"".join(chunks).rstrip(b"\0").decode("utf-8", errors="replace").strip()
    if response.endswith("OK"):
        return ScanResult(clean=True)
    if "FOUND" in response:
        sig = response.replace("stream:", "").replace("FOUND", "").strip()
        return ScanResult(clean=False, signature=sig or "malware")
    raise MalwareScanError(f"Unexpected ClamAV response: {response}")


def scan_bytes_for_malware(payload: bytes) -> ScanResult:
    """Run ClamAV scan when enabled; always reject EICAR test signatures."""
    if EICAR_SIGNATURE in payload:
        return ScanResult(clean=False, signature="EICAR-Test-File")

    if getattr(settings, "CLAMAV_ENABLED", False):
        host = str(getattr(settings, "CLAMAV_HOST", "clamav"))
        port = int(getattr(settings, "CLAMAV_PORT", 3310))
        timeout = int(getattr(settings, "CLAMAV_TIMEOUT_SECONDS", 15))
        return _scan_via_clamd(payload, host=host, port=port, timeout=timeout)

    return ScanResult(clean=True)
