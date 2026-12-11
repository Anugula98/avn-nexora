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
