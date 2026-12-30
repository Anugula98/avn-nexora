"""The seller's signature for invoices: a picture that staff upload or link to.

The picture is kept in the database and never gets a public address: anyone could copy it from
there. A link is read once, when it is saved, so a later change at that address changes no invoice.
"""

from __future__ import annotations

import http.client
import io
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from PIL import Image, ImageChops, ImageOps

from common.public_web import PinnedConnection, public_address

MAX_BYTES = 3 * 1024 * 1024
MAX_PIXELS = 40_000_000
SIZE = (900, 360)
#: From this brightness (0 to 255) on, a spot is paper.
PAPER = 195


def prepare_signature(payload: bytes) -> bytes:
    """The picture as a small PNG on white, without the empty paper around the signature."""
    if len(payload) > MAX_BYTES:
        raise ValidationError("The picture is larger than 3 MB.")
    try:
        with Image.open(io.BytesIO(payload), formats=("PNG", "JPEG", "WEBP")) as opened:
            if opened.width * opened.height > MAX_PIXELS:
                raise ValidationError("The picture has too many pixels.")
            picture = ImageOps.exif_transpose(opened).convert("RGBA")
    except ValidationError:
        raise
    except Exception as exc:  # noqa: BLE001 - Pillow raises many kinds for a damaged file
        raise ValidationError("This is not a PNG, JPEG or WebP picture.") from exc
    paper = Image.new("RGB", picture.size, "white")
    paper.paste(picture, mask=picture.getchannel("A"))
    # Paper in a photo is not quite white: make it so, and look for what is clearly darker.
    paper = paper.point(lambda value: min(255, value * 255 // PAPER))
    ink = ImageChops.invert(paper.convert("L")).point(lambda value: 255 if value > 40 else 0)
    box = ink.getbbox()
    if box is None:
        raise ValidationError("The picture is empty: no signature can be seen.")
    paper = paper.crop(box)
    paper.thumbnail(SIZE)
    out = io.BytesIO()
    paper.save(out, format="PNG", optimize=True)
    return out.getvalue()


def fetch_picture(url: str) -> bytes:
    """The file behind an https link. Follows no redirects: they could lead anywhere."""
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError as exc:
        raise ValidationError("This link is not valid.") from exc
    if parts.scheme != "https" or not parts.hostname or port not in (None, 443) or parts.username:
        raise ValidationError("Use a link that starts with https://")
    connection = PinnedConnection(parts.hostname, public_address(parts.hostname))
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    try:
        connection.request("GET", path, headers={"User-Agent": "shop", "Accept": "image/*"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValidationError(
                "This link does not open a picture directly. Download the picture and upload it."
            )
        payload = response.read(MAX_BYTES + 1)
    except (OSError, http.client.HTTPException, UnicodeError, ValueError) as exc:
        raise ValidationError("The picture could not be read from this link.") from exc
    finally:
        connection.close()
    return payload
