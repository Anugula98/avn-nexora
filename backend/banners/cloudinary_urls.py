"""Build fast, correctly sized Cloudinary links from a pasted link.

No API key or secret is needed: only public delivery links are used.
"""

import re
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError

HOST = "res.cloudinary.com"
_PATH = re.compile(r"^/(?P<cloud>[\w-]+)/(?P<kind>image|video)/upload/(?P<rest>[^?#]+)$")


def _parse(url):
    try:
        parts = urlsplit(url or "")
    except ValueError:
        return None
    if parts.scheme != "https" or parts.netloc != HOST:
        return None
    return _PATH.match(parts.path)


def _validate(url, kind):
    match = _parse(url)
    if not match or match["kind"] != kind:
        raise ValidationError(
            f"Paste the full Cloudinary {kind} link. It starts with "
            f"https://{HOST}/your-cloud/{kind}/upload/"
        )


def validate_cloudinary_image(url):
    _validate(url, "image")


def validate_cloudinary_video(url):
    _validate(url, "video")


def resized(url, width):
    """Same picture, at most `width` wide, in the best format for the browser."""
    m = _parse(url)
    if not m:
        return ""
    auto = "f_auto:video,q_auto" if m["kind"] == "video" else "f_auto,q_auto"
    # Added after any transformation already in the link, so that one still applies.
    segments = m["rest"].split("/")
    at = 0
    while (
        at < len(segments) - 1
        and re.match(r"^[a-z]{1,3}_[^/]+$", segments[at])
        and not re.match(r"^v\d+$", segments[at])
    ):
        at += 1
    segments.insert(at, f"c_limit,w_{int(width)},{auto}")
    return f"https://{HOST}/{m['cloud']}/{m['kind']}/upload/{'/'.join(segments)}"


def srcset(url, widths):
    return ", ".join(f"{resized(url, w)} {w}w" for w in widths) if _parse(url) else ""
