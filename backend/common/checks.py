"""System checks for deployment settings (run by manage.py check, and at server start)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.checks import Error, Warning, register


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
