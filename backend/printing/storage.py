from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import ClientError
from django.conf import settings
from django.core import signing

PRINTING_SIGN_SALT = "avn_nexora.printing.signed_url"


class SignedUrlError(ValueError):
    """Raised when a signed upload or download token is invalid or expired."""


def _use_s3() -> bool:
    return bool(
        getattr(settings, "S3_ENDPOINT_URL", "") and getattr(settings, "S3_ACCESS_KEY_ID", "")
    )


def _s3_bucket() -> str:
    return str(
        getattr(settings, "S3_PRIVATE_BUCKET_NAME", "")
        or getattr(settings, "S3_BUCKET_NAME", "avn-nexora-media")
    )


def _s3_client() -> Any:
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT_URL,
        aws_access_key_id=settings.S3_ACCESS_KEY_ID,
        aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY,
        region_name=settings.S3_REGION_NAME,
    )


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
    """Return (upload_url, upload_method) for direct-to-storage upload."""
    if _use_s3():
        client = _s3_client()
        url = client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": _s3_bucket(),
                "Key": storage_key,
                "ContentType": content_type,
            },
            ExpiresIn=expires_in,
        )
        return str(url), "PUT"

    token = sign_action_token(model_file_id=model_file_id, action="upload")
    return f"/api/v1/printing/files/{model_file_id}/direct-upload/?token={token}", "PUT"


def generate_download_url(
    *,
    model_file_id: str,
    storage_key: str,
    original_name: str,
    expires_in: int,
) -> str:
    """Return an expiring signed download URL for private storage."""
    safe_name = os.path.basename(original_name).replace('"', "")
    if _use_s3():
        client = _s3_client()
        url = client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": _s3_bucket(),
                "Key": storage_key,
                "ResponseContentDisposition": f'attachment; filename="{safe_name}"',
            },
            ExpiresIn=expires_in,
        )
        return str(url)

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
    """Save bytes to private S3/MinIO bucket or local private storage."""
    if _use_s3():
        client = _s3_client()
        client.put_object(
            Bucket=_s3_bucket(),
            Key=storage_key,
            Body=content,
            ContentType=content_type,
        )
        return
    save_local_object(storage_key, content)


def read_object_head_and_stats(
    storage_key: str, prefix_bytes: int = 8192
) -> tuple[bytes, int, str]:
    """Return (prefix_bytes, actual_size_bytes, sha256_hex) from private storage."""
    if _use_s3():
        client = _s3_client()
        try:
            obj = client.get_object(Bucket=_s3_bucket(), Key=storage_key)
        except ClientError as exc:
            raise FileNotFoundError("Uploaded object not found in storage.") from exc

        body = obj["Body"]
        hasher = hashlib.sha256()
        prefix = bytearray()
        total_size = 0
        while True:
            chunk = body.read(65536)
            if not chunk:
                break
            total_size += len(chunk)
            hasher.update(chunk)
            if len(prefix) < prefix_bytes:
                needed = prefix_bytes - len(prefix)
                prefix.extend(chunk[:needed])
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
    """Read full object bytes from S3/MinIO or local private storage."""
    if _use_s3():
        client = _s3_client()
        try:
            obj = client.get_object(Bucket=_s3_bucket(), Key=storage_key)
        except ClientError as exc:
            raise FileNotFoundError("File not found in storage.") from exc
        return bytes(obj["Body"].read())
    return read_local_object_bytes(storage_key)


def delete_object(storage_key: str) -> None:
    if _use_s3():
        client = _s3_client()
        client.delete_object(Bucket=_s3_bucket(), Key=storage_key)
        return

    path = _local_path(storage_key)
    if path.exists():
        path.unlink()
