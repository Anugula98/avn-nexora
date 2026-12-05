from __future__ import annotations

import io
import os
import struct
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

from printing.models import ModelFile

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".stl": ModelFile.FORMAT_STL,
    ".3mf": ModelFile.FORMAT_3MF,
    ".obj": ModelFile.FORMAT_OBJ,
    ".step": ModelFile.FORMAT_STEP,
    ".stp": ModelFile.FORMAT_STEP,
}

ALLOWED_MIME_TYPES: dict[str, set[str]] = {
    ModelFile.FORMAT_STL: {
        "model/stl",
        "application/sla",
        "application/vnd.ms-pki.stl",
        "application/octet-stream",
        "text/plain",
    },
    ModelFile.FORMAT_3MF: {
        "model/3mf",
        "application/vnd.ms-package.3dmanufacturing-3dmodel+xml",
        "application/zip",
        "application/octet-stream",
    },
    ModelFile.FORMAT_OBJ: {
        "model/obj",
        "text/plain",
        "application/octet-stream",
    },
    ModelFile.FORMAT_STEP: {
        "model/step",
        "application/step",
        "application/sla",
        "text/plain",
        "application/octet-stream",
    },
}

DANGEROUS_MAGIC_PREFIXES: tuple[tuple[bytes, str], ...] = (
    (b"MZ", "Executable file (PE/MZ) is not allowed."),
    (b"\x7fELF", "Executable file (ELF) is not allowed."),
    (b"\xfe\xed\xfa\xce", "Executable file (Mach-O) is not allowed."),
    (b"\xfe\xed\xfa\xcf", "Executable file (Mach-O) is not allowed."),
    (b"\xca\xfe\xba\xbe", "Executable/class binary is not allowed."),
    (b"#!", "Script file is not allowed."),
    (b"%PDF-", "PDF file is not a valid 3D model."),
    (b"\x89PNG\r\n\x1a\n", "Image file (PNG) is not a valid 3D model."),
    (b"\xff\xd8\xff", "Image file (JPEG) is not a valid 3D model."),
)

OBJ_LINE_PREFIXES = ("#", "v ", "vt ", "vn ", "vp ", "f ", "o ", "g ", "s ", "mtllib ", "usemtl ")


class ModelFileValidationError(ValueError):
    """Raised when an uploaded model file fails pre- or post-upload checks."""


@dataclass(frozen=True)
class PreUploadSpec:
    clean_name: str
    model_format: str
    declared_mime_type: str
    size_bytes: int
    manual_review_required: bool


def validate_pre_upload(
    *,
    original_name: str,
    size_bytes: int,
    declared_mime_type: str,
    max_file_size_bytes: int,
) -> PreUploadSpec:
    """Validate filename extension, declared MIME type, and size before issuing upload URL."""
    clean_name = os.path.basename((original_name or "").strip())
    if not clean_name:
        raise ModelFileValidationError("A non-empty filename is required.")

    _, ext = os.path.splitext(clean_name.lower())
    model_format = ALLOWED_EXTENSIONS.get(ext)
    if not model_format:
        raise ModelFileValidationError(
            "Unsupported file extension. Allowed formats: .stl, .3mf, .obj, .step, .stp."
        )

    if size_bytes <= 0:
        raise ModelFileValidationError("File size must be greater than 0 bytes.")
    if size_bytes > max_file_size_bytes:
        max_mb = max_file_size_bytes // (1024 * 1024)
        raise ModelFileValidationError(f"File exceeds maximum allowed size of {max_mb} MB.")

    mime = (declared_mime_type or "").split(";")[0].strip().lower()
    if mime and mime not in ALLOWED_MIME_TYPES[model_format]:
        raise ModelFileValidationError(
            f"Declared MIME type '{mime}' is not valid for {model_format.upper()} files."
        )

    return PreUploadSpec(
        clean_name=clean_name,
        model_format=model_format,
        declared_mime_type=mime or "application/octet-stream",
        size_bytes=size_bytes,
        manual_review_required=(model_format == ModelFile.FORMAT_STEP),
    )


def validate_file_content(
    *,
    model_format: str,
    data_prefix: bytes,
    actual_size: int,
    max_file_size_bytes: int,
) -> None:
    """Validate actual uploaded size, dangerous signatures, and format magic bytes."""
    if actual_size <= 0:
        raise ModelFileValidationError("Uploaded file is empty.")
    if actual_size > max_file_size_bytes:
        max_mb = max_file_size_bytes // (1024 * 1024)
        raise ModelFileValidationError(
            f"Uploaded file exceeds maximum allowed size of {max_mb} MB."
        )

    for magic, reason in DANGEROUS_MAGIC_PREFIXES:
        if data_prefix.startswith(magic):
            raise ModelFileValidationError(reason)

    if model_format == ModelFile.FORMAT_3MF:
        if not (data_prefix.startswith(b"PK\x03\x04") or data_prefix.startswith(b"PK\x05\x06")):
            raise ModelFileValidationError("Invalid 3MF file: expected ZIP archive header.")
        return

    if model_format == ModelFile.FORMAT_STL:
        stripped = data_prefix.lstrip()
        if stripped.startswith(b"solid"):
            if b"\x00" in data_prefix[:512]:
                raise ModelFileValidationError("Invalid ASCII STL file: unexpected binary bytes.")
            return
        if len(data_prefix) < 84 or actual_size < 84:
            raise ModelFileValidationError("Invalid STL file: file is too small.")
        triangle_count = struct.unpack("<I", data_prefix[80:84])[0]
        expected_size = 84 + triangle_count * 50
        if expected_size != actual_size:
            raise ModelFileValidationError(
                "Invalid binary STL file: header triangle count does not match file size."
            )
        return

    if model_format == ModelFile.FORMAT_OBJ:
        if b"\x00" in data_prefix:
            raise ModelFileValidationError("Invalid OBJ file: binary content is not allowed.")
        try:
            text = data_prefix.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ModelFileValidationError(
                "Invalid OBJ file: file must be UTF-8/ASCII text."
            ) from exc
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if not any(line.startswith(OBJ_LINE_PREFIXES) or line in ("v", "f") for line in lines):
            raise ModelFileValidationError("Invalid OBJ file: missing OBJ geometry directives.")
        return

    if model_format == ModelFile.FORMAT_STEP:
        if b"\x00" in data_prefix:
            raise ModelFileValidationError("Invalid STEP file: binary content is not allowed.")
        try:
            text = data_prefix.decode("utf-8", errors="strict").lstrip()
        except UnicodeDecodeError as exc:
            raise ModelFileValidationError(
                "Invalid STEP file: file must be UTF-8/ASCII text."
            ) from exc
        if not text.startswith("ISO-10303-21;"):
            raise ModelFileValidationError("Invalid STEP file: missing 'ISO-10303-21;' header.")
        return

    raise ModelFileValidationError(f"Unsupported model format '{model_format}'.")


ALLOWED_IMAGE_EXTENSIONS: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def validate_image_asset(
    *,
    original_name: str,
    payload: bytes,
    max_size_bytes: int = 10 * 1024 * 1024,
) -> str:
    """Validate uploaded photo/logo for personalised orders; return canonical MIME type."""
    clean_name = os.path.basename((original_name or "").strip())
    if not clean_name:
        raise ModelFileValidationError("A non-empty filename is required.")

    _, ext = os.path.splitext(clean_name.lower())
    expected_mime = ALLOWED_IMAGE_EXTENSIONS.get(ext)
    if not expected_mime:
        raise ModelFileValidationError(
            "Unsupported image format. Allowed: .png, .jpg, .jpeg, .webp."
        )

    if len(payload) == 0:
        raise ModelFileValidationError("Uploaded image file is empty.")
    if len(payload) > max_size_bytes:
        max_mb = max(1, max_size_bytes // (1024 * 1024))
        raise ModelFileValidationError(f"Image exceeds maximum allowed size of {max_mb} MB.")

    for magic, reason in DANGEROUS_MAGIC_PREFIXES:
        if magic in (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff"):
            continue
        if payload.startswith(magic):
            raise ModelFileValidationError(reason)

    try:
        with Image.open(io.BytesIO(payload)) as img:
            img.verify()
    except (UnidentifiedImageError, Exception) as exc:
        raise ModelFileValidationError("Invalid or corrupted image file.") from exc

    return expected_mime
