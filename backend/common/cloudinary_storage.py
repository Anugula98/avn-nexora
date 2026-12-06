from __future__ import annotations

from urllib.parse import urlparse

import cloudinary
from django.conf import settings


def is_cloudinary_configured() -> bool:
    """Return True if Cloudinary credentials are configured in Django settings."""
    if getattr(settings, "CLOUDINARY_URL", ""):
        return True
    return bool(
        getattr(settings, "CLOUDINARY_CLOUD_NAME", "")
        and getattr(settings, "CLOUDINARY_API_KEY", "")
        and getattr(settings, "CLOUDINARY_API_SECRET", "")
    )


def configure_cloudinary() -> None:
    """Configure the Cloudinary SDK from Django settings."""
    cloudinary_url = getattr(settings, "CLOUDINARY_URL", "")
    if cloudinary_url:
        parsed = urlparse(cloudinary_url)
        cloudinary.config(
            cloud_name=parsed.hostname or "",
            api_key=parsed.username or "",
            api_secret=parsed.password or "",
            secure=True,
        )
        return

    cloudinary.config(
        cloud_name=getattr(settings, "CLOUDINARY_CLOUD_NAME", ""),
        api_key=getattr(settings, "CLOUDINARY_API_KEY", ""),
        api_secret=getattr(settings, "CLOUDINARY_API_SECRET", ""),
        secure=True,
    )
