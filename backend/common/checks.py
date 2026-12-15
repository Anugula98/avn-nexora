"""System checks for deployment settings (run by manage.py check, and at server start)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.checks import Error, Warning, register

from integrations.shipping import COURIERS, courier_problem, server_courier


@register("security")
def check_malware_scanning(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """Uploads must be scanned where REQUIRE_MALWARE_SCAN is set (production settings).

    Without ClamAV, printing.scanner treats every upload except the EICAR test file as clean.
    """
    if not getattr(settings, "REQUIRE_MALWARE_SCAN", False) or getattr(
        settings, "CLAMAV_ENABLED", False
    ):
        return []
    if getattr(settings, "ALLOW_UNSCANNED_UPLOADS", False):
        return [
            Warning(
                "Uploaded files are NOT scanned for malware (ALLOW_UNSCANNED_UPLOADS is set).",
                hint="Acceptable for a staging stack only. Set CLAMAV_ENABLED for production.",
                id="avn.W001",
            )
        ]
    return [
        Error(
            "CLAMAV_ENABLED is off: uploaded files would not be scanned for malware.",
            hint="Run clamd and set CLAMAV_ENABLED=True, CLAMAV_HOST and CLAMAV_PORT. "
            "To run without scanning on purpose (staging only), set ALLOW_UNSCANNED_UPLOADS=True.",
            id="avn.E001",
        )
    ]


@register("security")
def check_cloudinary(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """Half-set credentials would silently turn uploads off; none means files on this disk."""
    if getattr(settings, "CLOUDINARY_URL", ""):
        return []
    names = ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")
    missing = [name for name in names if not getattr(settings, name, "")]
    if missing and len(missing) < len(names):
        return [
            Error(
                f"Cloudinary is only partly configured. Missing: {', '.join(missing)}.",
                hint="Set CLOUDINARY_URL, or all three CLOUDINARY_* values, or none of them.",
                id="avn.E002",
            )
        ]
    if missing and getattr(settings, "WARN_LOCAL_FILE_STORAGE", False):
        return [
            Warning(
                "Cloudinary is not configured: uploaded files stay on this server's disk.",
                hint="Hosts such as Render empty the disk at every deploy. Set CLOUDINARY_URL, or "
                "mount a persistent, backed-up volume and silence this with "
                "ALLOW_LOCAL_FILE_STORAGE=True.",
                id="avn.W002",
            )
        ]
    return []


@register("security")
def check_courier(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """Production ships with a real courier, or not at all (launch gate L-56).

    Looks at the server's settings only: the flags that choose between the couriers are in the
    database, which may not be reachable here. Django admin warns when a flag has no login.
    """
    if not settings.REQUIRE_COURIER:
        return []
    names = [server_courier()] if server_courier() else list(COURIERS)
    problems = [courier_problem(name) for name in names]
    if not all(problems):
        return []
    if settings.ALLOW_FAKE_COURIER:
        return [
            Warning(
                "Shipments use the fake courier (ALLOW_FAKE_COURIER is set): nothing is delivered.",
                hint="Acceptable for a staging stack only.",
                id="avn.W003",
            )
        ]
    return [
        Error(
            " ".join(problems),
            hint="One courier is enough. See docs/INTEGRATIONS.md. To run with the fake courier on "
            "purpose (staging only), set ALLOW_FAKE_COURIER=True.",
            id="avn.E003",
        )
    ]
