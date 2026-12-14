"""Type and size checks for files that are about to be published (pictures and product PDFs).

The name and the type sent by the browser are only claims, so the content decides.
"""

from __future__ import annotations

import io
from typing import Any

from PIL import Image

# Pillow format: file extension
PICTURE_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "AVIF": ".avif"}
MAX_PICTURE_BYTES = 10 * 1024 * 1024
MAX_PDF_BYTES = 10 * 1024 * 1024


class UploadRejectedError(ValueError):
    """The file is not of an allowed type or is too large. The message is safe to show."""


def read_upload(file_obj: Any, *, max_bytes: int) -> bytes:
    """The whole file, without reading more than the limit into memory."""
    if isinstance(file_obj, bytes):
        data = file_obj
    else:
        file_obj.seek(0)
        data = file_obj.read(max_bytes + 1)
        file_obj.seek(0)
    if len(data) > max_bytes:
        limit = max_bytes // (1024 * 1024)
        raise UploadRejectedError(f"The file must not be larger than {limit} MB.")
    return data


def check_picture(file_obj: Any, *, max_bytes: int = MAX_PICTURE_BYTES) -> tuple[bytes, str]:
    """Return (content, extension) of a real JPEG, PNG, WebP or AVIF picture."""
    data = read_upload(file_obj, max_bytes=max_bytes)
    try:
        with Image.open(io.BytesIO(data), formats=list(PICTURE_FORMATS)) as picture:
            extension = PICTURE_FORMATS[str(picture.format)]
            picture.verify()
    except Exception as exc:  # Pillow raises many types for damaged or hostile files
        raise UploadRejectedError(
            "The file is not a valid picture. Use a JPEG, PNG, WebP or AVIF file."
        ) from exc
    return data, extension


def check_pdf(file_obj: Any) -> bytes:
    data = read_upload(file_obj, max_bytes=MAX_PDF_BYTES)
    if not data.startswith(b"%PDF-"):
        raise UploadRejectedError("The file is not a PDF.")
    return data


def is_private_folder(folder: str) -> bool:
    return "private" in folder.lower().strip("/").split("/")
