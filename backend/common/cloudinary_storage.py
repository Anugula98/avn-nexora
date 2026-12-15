from __future__ import annotations

import re
from urllib.parse import urlparse

import cloudinary
import cloudinary.utils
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


def cloudinary_url_is_usable(url: str) -> bool:
    """True for cloudinary://<key>:<secret>@<cloud name>, without quotes, brackets or spaces."""
    return bool(re.match(r"cloudinary://[^\s<>\"':@/]+:[^\s<>\"':@/]+@[\w-]+(?:[/?]\S*)?\Z", url))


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


def catalog_image_url(public_id: str, width: int) -> str:
    url, _ = cloudinary.utils.cloudinary_url(
        public_id, width=width, crop="limit", fetch_format="auto", quality="auto", secure=True,
    )
    return str(url)


def get_allowed_cloudinary_domains() -> tuple[str, ...]:
    """Return normalized allowed Cloudinary hostnames from settings."""
    raw = getattr(settings, "CLOUDINARY_ALLOWED_DOMAINS", ["res.cloudinary.com"])
    entries = raw.split(",") if isinstance(raw, str) else list(raw)
    domains: list[str] = []
    for entry in entries:
        item = str(entry).strip()
        if not item:
            continue
        parsed = urlparse(item) if "://" in item else urlparse(f"https://{item}")
        host = (parsed.netloc or parsed.path.split("/")[0]).strip().lower()
        if host and host not in domains:
            domains.append(host)
    return tuple(domains) or ("res.cloudinary.com",)


def editorial_image_sources(url: str, widths: tuple[int, ...]) -> list[dict[str, str | int]]:
    """Resize public, versioned Cloudinary images using bounded rendition sizes."""
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc.lower() not in get_allowed_cloudinary_domains()
        or parsed.query
    ):
        return []
    if not re.match(r"^/[^/]+/image/upload/v[0-9]+/", parsed.path):
        return []
    return [
        {
            "width": width,
            "src": url.replace(
                "/image/upload/", f"/image/upload/f_auto,q_auto,c_limit,w_{width}/", 1
            ),
        }
        for width in widths
    ]


def resized_image_url(url: str, transformation: str) -> str:
    """A resized copy of a Cloudinary image address, or "" when Cloudinary does not host it."""
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc.lower() not in get_allowed_cloudinary_domains()
        or not re.match(r"^/[^/]+/image/upload/", parsed.path)
    ):
        return ""
    return url.replace("/image/upload/", f"/image/upload/f_auto,q_auto,{transformation}/", 1)
