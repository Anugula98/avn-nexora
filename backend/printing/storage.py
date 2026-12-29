from __future__ import annotations

import hashlib
import http.client
import io
import logging
import shutil
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import IO, Any

import cloudinary.uploader
import cloudinary.utils
from django.conf import settings
from django.core import signing
from rest_framework import status
from rest_framework.exceptions import APIException

from common.cloudinary_storage import configure_cloudinary, is_cloudinary_configured

logger = logging.getLogger(__name__)

PRINTING_SIGN_SALT = "avn_nexora.printing.signed_url"
STORAGE_TIMEOUT_SECONDS = 30


class SignedUrlError(ValueError):
    """Raised when a signed upload or download token is invalid or expired."""


class StorageUnavailableError(APIException):
    """Private storage did not answer. The API turns this into a 503, so callers can let it pass."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "File storage is temporarily unavailable. Please try again in a few minutes."
    default_code = "storage_unavailable"


def _fetch(storage_key: str) -> http.client.HTTPResponse:
    """Open a stored Cloudinary file; a missing file and an outage are different errors."""
    url = _cloudinary_download_url(storage_key, expires_in=300)
    if not url.startswith(("https://", "http://")):
        raise ValueError("Invalid Cloudinary download URL.")
    req = urllib.request.Request(url)  # noqa: S310
    try:
        response: http.client.HTTPResponse = urllib.request.urlopen(  # noqa: S310
            req, timeout=STORAGE_TIMEOUT_SECONDS
        )
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise FileNotFoundError("File not found in storage.") from exc
        logger.error("Private storage answered %s for %s", exc.code, storage_key)
        raise StorageUnavailableError from exc
    except (OSError, http.client.HTTPException) as exc:
        logger.error("Private storage could not be reached for %s: %s", storage_key, exc)
        raise StorageUnavailableError from exc
    return response


def _use_cloudinary() -> bool:
    return is_cloudinary_configured()


def _cloudinary_public_id(storage_key: str) -> str:
    prefix = getattr(settings, "CLOUDINARY_FOLDER_PREFIX", "avn-nexora").strip("/")
    clean_key = storage_key.lstrip("/")
    return f"{prefix}/private/{clean_key}" if prefix else f"private/{clean_key}"


def _cloudinary_download_url(
    storage_key: str, *, expires_in: int = 300, attachment: bool = False
) -> str:
    configure_cloudinary()
    public_id = _cloudinary_public_id(storage_key)
    options: dict[str, object] = {
        "resource_type": "raw",
        "type": "private",
        "expires_at": int(time.time()) + expires_in,
    }
    if attachment:
        options["attachment"] = True
    return str(cloudinary.utils.private_download_url(public_id, "", **options))


def _local_root() -> Path:
    root = Path(getattr(settings, "PRIVATE_STORAGE_ROOT", settings.BASE_DIR / "private_storage"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def _local_path(storage_key: str) -> Path:
    root = _local_root().resolve()
    candidate = (root / storage_key).resolve()
    if root not in candidate.parents and candidate != root:
        raise ValueError("Invalid storage key path.")
    candidate.parent.mkdir(parents=True, exist_ok=True)
    return candidate


def sign_action_token(*, model_file_id: str, action: str) -> str:
    return signing.dumps(
        {"model_file_id": model_file_id, "action": action}, salt=PRINTING_SIGN_SALT
    )


def verify_action_token(
    *, token: str, model_file_id: str, action: str, max_age_seconds: int
) -> None:
    try:
        payload = signing.loads(token, salt=PRINTING_SIGN_SALT, max_age=max_age_seconds)
    except signing.SignatureExpired as exc:
        raise SignedUrlError("Signed URL has expired.") from exc
    except signing.BadSignature as exc:
        raise SignedUrlError("Invalid signed URL.") from exc

    if payload.get("model_file_id") != model_file_id or payload.get("action") != action:
        raise SignedUrlError("Signed URL does not match target file or action.")


def generate_upload_url(
    *,
    model_file_id: str,
    storage_key: str,
    content_type: str,
    expires_in: int,
) -> tuple[str, str]:
    """Return (upload_url, upload_method). The link leads past the shop's server if it can."""
    token = sign_action_token(model_file_id=model_file_id, action="upload")
    path = f"/api/v1/printing/files/{model_file_id}/direct-upload/?token={token}"
    return f"{settings.PUBLIC_API_ORIGIN}{path}", "PUT"


def generate_download_url(
    *,
    model_file_id: str,
    storage_key: str,
    original_name: str,
    expires_in: int,
) -> str:
    """Return an expiring signed download URL for private storage."""
    if _use_cloudinary():
        return _cloudinary_download_url(storage_key, expires_in=expires_in, attachment=True)

    token = sign_action_token(model_file_id=model_file_id, action="download")
    return f"/api/v1/printing/files/{model_file_id}/signed-download/?token={token}"


def save_local_object(storage_key: str, content: bytes) -> None:
    path = _local_path(storage_key)
    path.write_bytes(content)


def save_private_object(
    storage_key: str,
    content: bytes,
    content_type: str = "application/octet-stream",
) -> None:
    """Save bytes to private Cloudinary storage or local private storage."""
    save_private_file(storage_key, io.BytesIO(content))


def save_private_file(storage_key: str, file: IO[bytes]) -> None:
    """Like save_private_object, for a file that is already on disk."""
    if _use_cloudinary():
        configure_cloudinary()
        try:
            cloudinary.uploader.upload(
                file,
                public_id=_cloudinary_public_id(storage_key),
                resource_type="raw",
                type="private",
                overwrite=True,
                timeout=STORAGE_TIMEOUT_SECONDS,
            )
        except Exception as exc:  # the SDK lets connection errors of several libraries through
            logger.exception("Private storage did not accept %s", storage_key)
            raise StorageUnavailableError from exc
        return
    with _local_path(storage_key).open("wb") as target:
        shutil.copyfileobj(file, target)


def read_object_head_and_stats(
    storage_key: str, prefix_bytes: int = 8192
) -> tuple[bytes, int, str]:
    """Return (prefix_bytes, actual_size_bytes, sha256_hex) from private storage."""
    if _use_cloudinary():
        hasher = hashlib.sha256()
        prefix = bytearray()
        total_size = 0
        try:
            with _fetch(storage_key) as resp:
                while chunk := resp.read(65536):
                    total_size += len(chunk)
                    hasher.update(chunk)
                    if len(prefix) < prefix_bytes:
                        prefix.extend(chunk[: prefix_bytes - len(prefix)])
        except FileNotFoundError:
            raise
        except (OSError, http.client.HTTPException) as exc:
            raise StorageUnavailableError from exc
        return bytes(prefix), total_size, hasher.hexdigest()

    path = _local_path(storage_key)
    if not path.exists():
        raise FileNotFoundError("Uploaded object not found in storage.")

    hasher = hashlib.sha256()
    prefix = bytearray()
    total_size = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            total_size += len(chunk)
            hasher.update(chunk)
            if len(prefix) < prefix_bytes:
                needed = prefix_bytes - len(prefix)
                prefix.extend(chunk[:needed])
    return bytes(prefix), total_size, hasher.hexdigest()


def read_local_object_bytes(storage_key: str) -> bytes:
    path = _local_path(storage_key)
    if not path.exists():
        raise FileNotFoundError("File not found in storage.")
    return path.read_bytes()


def read_object_bytes(storage_key: str) -> bytes:
    """Read full object bytes from private Cloudinary storage or local private storage."""
    if _use_cloudinary():
        try:
            with _fetch(storage_key) as resp:
                return bytes(resp.read())
        except FileNotFoundError:
            raise
        except (OSError, http.client.HTTPException) as exc:
            raise StorageUnavailableError from exc
    return read_local_object_bytes(storage_key)


def delete_object(storage_key: str) -> None:
    if _use_cloudinary():
        configure_cloudinary()
        cloudinary.uploader.destroy(
            _cloudinary_public_id(storage_key),
            resource_type="raw",
            type="private",
            invalidate=True,
            timeout=STORAGE_TIMEOUT_SECONDS,
        )
        return

    path = _local_path(storage_key)
    if path.exists():
        path.unlink()


def purge_file_rows(rows: Iterable[Any], *, delete: Callable[[str], None] = delete_object) -> int:
    """Delete each row's stored file and then the row (PROD-095).

    A row whose file could not be deleted stays, so that the next run tries again.
    """
    done = 0
    for row in rows:
        try:
            delete(row.storage_key)
        except Exception:  # noqa: BLE001 - one bad file must not hold up the others
            logger.warning("Could not delete old file %s", row.storage_key, exc_info=True)
            continue
        row.delete()
        done += 1
    return done
