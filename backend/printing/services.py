from __future__ import annotations

import hashlib
import logging
import os
import tempfile
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Protocol

from django.apps import apps
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from accounts.rbac import has_permission
from audit.services import record_audit_event
from common.cloudinary_storage import is_cloudinary_configured
from common.queueing import enqueue
from printing.analyzer import MeshAnalysisError, analyze_mesh_payload, fits_printer
from printing.models import (
    DesignRevision,
    ModelConfiguration,
    ModelFile,
    PersonalisedAsset,
    PersonalisedOrder,
    PersonalisedProductType,
    PrintColor,
    PrintDeliveryOption,
    PrinterProfile,
    PrintFinishOption,
    PrintInfillOption,
    PrintingStorageSettings,
    PrintLayerHeight,
    PrintMaterial,
)
from printing.scanner import MalwareScanError, scan_bytes_for_malware
from printing.storage import (
    SignedUrlError,
    StorageUnavailableError,
    delete_object,
    generate_download_url,
    generate_upload_url,
    purge_file_rows,
    read_object_bytes,
    read_object_head_and_stats,
    save_private_file,
    save_private_object,
    verify_action_token,
)
from printing.validators import (
    ModelFileValidationError,
    validate_file_content,
    validate_image_asset,
    validate_pre_upload,
)

logger = logging.getLogger(__name__)
MAX_PERSONALISED_IMAGE_BYTES = 10 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 1024 * 1024


class SupportsRead(Protocol):
    def read(self, size: int, /) -> bytes: ...


class ModelFilePermissionError(PermissionError):
    """Raised when a user/session is not authorized to access a ModelFile."""


class ModelFileStateError(ValueError):
    """Raised when a ModelFile is not in a valid state for the requested action."""


def get_storage_settings() -> PrintingStorageSettings:
    return PrintingStorageSettings.get_solo()


def _max_size_bytes(settings_obj: PrintingStorageSettings) -> int:
    return int(settings_obj.max_file_size_mb) * 1024 * 1024


def can_access_model_file(
    model_file: ModelFile,
    *,
    user: Any,
    session_key: str,
) -> bool:
    if user is not None and getattr(user, "is_authenticated", False):
        if model_file.owner_id == user.pk:
            return True
        if has_permission(user, "accounts.manage_quotation"):
            return True
        return False

    return bool(
        session_key and model_file.owner_id is None and model_file.session_key == session_key
    )


def assert_model_file_access(
    model_file: ModelFile,
    *,
    user: Any,
    session_key: str,
) -> None:
    if not can_access_model_file(model_file, user=user, session_key=session_key):
        raise ModelFilePermissionError("You do not have permission to access this model file.")


def list_model_files(*, user: Any, session_key: str) -> list[ModelFile]:
    if user is not None and getattr(user, "is_authenticated", False):
        return list(
            ModelFile.objects.filter(owner_id=user.pk)
            .exclude(status=ModelFile.STATUS_EXPIRED)
            .order_by("-created_at")
        )
    if not session_key:
        return []
    return list(
        ModelFile.objects.filter(owner__isnull=True, session_key=session_key)
        .exclude(status=ModelFile.STATUS_EXPIRED)
        .order_by("-created_at")
    )


def init_model_upload(
    *,
    user: Any,
    session_key: str,
    original_name: str,
    size_bytes: int,
    declared_mime_type: str = "",
) -> dict[str, Any]:
    """Validate pre-upload metadata, create pending ModelFile, and return signed upload URL."""
    storage_settings = get_storage_settings()
    spec = validate_pre_upload(
        original_name=original_name,
        size_bytes=size_bytes,
        declared_mime_type=declared_mime_type,
        max_file_size_bytes=_max_size_bytes(storage_settings),
    )

    file_id = uuid.uuid4()
    _, ext = os.path.splitext(spec.clean_name.lower())
    owner_segment = (
        f"user-{user.pk}" if getattr(user, "is_authenticated", False) else f"guest-{session_key}"
    )
    storage_key = f"printing/models/{owner_segment}/{file_id}{ext}"

    now = timezone.now()
    expires_at = now + timedelta(hours=storage_settings.abandoned_upload_retention_hours)

    model_file = ModelFile.objects.create(
        id=file_id,
        owner=user if getattr(user, "is_authenticated", False) else None,
        session_key="" if getattr(user, "is_authenticated", False) else session_key,
        original_name=spec.clean_name,
        size_bytes=spec.size_bytes,
        format=spec.model_format,
        declared_mime_type=spec.declared_mime_type,
        storage_key=storage_key,
        status=ModelFile.STATUS_PENDING_UPLOAD,
        manual_review_required=spec.manual_review_required,
        expires_at=expires_at,
    )

    upload_url, upload_method = generate_upload_url(
        model_file_id=str(model_file.id),
        storage_key=model_file.storage_key,
        content_type=model_file.declared_mime_type,
        expires_in=storage_settings.signed_url_expiry_seconds,
    )

    return {
        "model_file": model_file,
        "upload_url": upload_url,
        "upload_method": upload_method,
        "expires_in": storage_settings.signed_url_expiry_seconds,
    }


def store_direct_upload(
    *,
    model_file: ModelFile,
    token: str,
    body: SupportsRead,
) -> None:
    """Verify the signed upload token, then pass the request body on to private storage.

    The body goes to a temporary file in small pieces: several customers may be sending files
    slowly at the same time. The token is checked first, so a slow upload may outlast it.
    """
    if model_file.status != ModelFile.STATUS_PENDING_UPLOAD:
        raise ModelFileStateError("Model file is no longer accepting uploads.")

    storage_settings = get_storage_settings()
    verify_action_token(
        token=token,
        model_file_id=str(model_file.id),
        action="upload",
        max_age_seconds=storage_settings.signed_url_expiry_seconds,
    )
    max_bytes = _max_size_bytes(storage_settings)
    with tempfile.TemporaryFile() as received:
        while chunk := body.read(UPLOAD_CHUNK_BYTES):
            received.write(chunk)
            if received.tell() > max_bytes:
                max_mb = storage_settings.max_file_size_mb
                raise ModelFileValidationError(
                    f"Uploaded file exceeds maximum allowed size of {max_mb} MB."
                )
        received.seek(0)
        save_private_file(model_file.storage_key, received)


def complete_model_upload(
    *,
    model_file: ModelFile,
    user: Any,
    session_key: str,
) -> ModelFile:
    """Verify uploaded object in storage (size, magic bytes, SHA-256) and finalize status."""
    assert_model_file_access(model_file, user=user, session_key=session_key)

    if model_file.status in (ModelFile.STATUS_UPLOADED, ModelFile.STATUS_MANUAL_REVIEW_ONLY):
        return model_file
    if model_file.status != ModelFile.STATUS_PENDING_UPLOAD:
        raise ModelFileStateError(f"Cannot complete upload in status '{model_file.status}'.")

    storage_settings = get_storage_settings()
    try:
        prefix, actual_size, sha256_hex = read_object_head_and_stats(model_file.storage_key)
    except FileNotFoundError as exc:
        raise ModelFileValidationError("Uploaded file was not found in storage.") from exc

    try:
        validate_file_content(
            model_format=model_file.format,
            data_prefix=prefix,
            actual_size=actual_size,
            max_file_size_bytes=_max_size_bytes(storage_settings),
        )
    except ModelFileValidationError as exc:
        try:
            delete_object(model_file.storage_key)
        except Exception:
            logger.warning(
                "Failed to delete rejected model object %s", model_file.storage_key, exc_info=True
            )
        model_file.status = ModelFile.STATUS_REJECTED
        model_file.rejection_reason = str(exc)[:500]
        model_file.save(update_fields=["status", "rejection_reason", "updated_at"])
        record_audit_event(  # transaction-ok: a rejection must stay on record
            action="reject_upload",
            model_name="printing.ModelFile",
            object_id=str(model_file.id),
            actor=user,
            new_values={"status": model_file.status, "reason": model_file.rejection_reason},
        )
        raise

    now = timezone.now()
    final_status = (
        ModelFile.STATUS_MANUAL_REVIEW_ONLY
        if model_file.manual_review_required
        else ModelFile.STATUS_UPLOADED
    )
    model_file.size_bytes = actual_size
    model_file.checksum_sha256 = sha256_hex
    model_file.status = final_status
    model_file.analysis_status = ModelFile.ANALYSIS_PENDING
    model_file.uploaded_at = now
    model_file.expires_at = now + timedelta(days=storage_settings.completed_upload_retention_days)
    model_file.save(
        update_fields=[
            "size_bytes",
            "checksum_sha256",
            "status",
            "analysis_status",
            "uploaded_at",
            "expires_at",
            "updated_at",
        ]
    )
    record_audit_event(  # transaction-ok: a rejection must stay on record
        action="complete_upload",
        model_name="printing.ModelFile",
        object_id=str(model_file.id),
        actor=user,
        new_values={
            "status": model_file.status,
            "format": model_file.format,
            "size_bytes": model_file.size_bytes,
            "checksum_sha256": model_file.checksum_sha256,
        },
    )
    if not model_file.manual_review_required:
        from printing.tasks import analyze_model_file

        # Shown as a failed check rather than waiting for ever.
        enqueue(
            analyze_model_file,
            str(model_file.id),
            on_failure=lambda: mark_analysis_failure(
                model_file_id=str(model_file.id), error="The check could not be started."
            ),
        )
    return model_file


def get_authorized_download_url(
    *,
    model_file: ModelFile,
    user: Any,
    session_key: str,
) -> dict[str, Any]:
    assert_model_file_access(model_file, user=user, session_key=session_key)
    if model_file.status not in (ModelFile.STATUS_UPLOADED, ModelFile.STATUS_MANUAL_REVIEW_ONLY):
        raise ModelFileStateError("Model file is not available for download.")

    storage_settings = get_storage_settings()
    url = generate_download_url(
        model_file_id=str(model_file.id),
        storage_key=model_file.storage_key,
        original_name=model_file.original_name,
        expires_in=storage_settings.signed_url_expiry_seconds,
    )
    return {
        "download_url": url,
        "expires_in": storage_settings.signed_url_expiry_seconds,
    }


def verify_signed_download(*, model_file: ModelFile, token: str) -> None:
    if model_file.status not in (ModelFile.STATUS_UPLOADED, ModelFile.STATUS_MANUAL_REVIEW_ONLY):
        raise SignedUrlError("Model file is not available for download.")
    storage_settings = get_storage_settings()
    verify_action_token(
        token=token,
        model_file_id=str(model_file.id),
        action="download",
        max_age_seconds=storage_settings.signed_url_expiry_seconds,
    )


@transaction.atomic
def claim_guest_model_files(*, session_key: str, user_id: int) -> int:
    """Attach guest session-bound model uploads to the authenticated user on login."""
    if not session_key:
        return 0
    return int(
        ModelFile.objects.filter(
            owner__isnull=True,
            session_key=session_key,
        )
        .exclude(status=ModelFile.STATUS_EXPIRED)
        .update(owner_id=user_id, session_key="")
    )


@transaction.atomic
def update_storage_settings(
    *,
    actor: Any,
    data: dict[str, Any],
) -> PrintingStorageSettings:
    settings_obj = get_storage_settings()
    old_values = {
        "max_file_size_mb": settings_obj.max_file_size_mb,
        "abandoned_upload_retention_hours": settings_obj.abandoned_upload_retention_hours,
        "completed_upload_retention_days": settings_obj.completed_upload_retention_days,
        "signed_url_expiry_seconds": settings_obj.signed_url_expiry_seconds,
    }
    for field in old_values:
        if field in data:
            setattr(settings_obj, field, data[field])
    settings_obj.save()

    new_values = {
        "max_file_size_mb": settings_obj.max_file_size_mb,
        "abandoned_upload_retention_hours": settings_obj.abandoned_upload_retention_hours,
        "completed_upload_retention_days": settings_obj.completed_upload_retention_days,
        "signed_url_expiry_seconds": settings_obj.signed_url_expiry_seconds,
    }
    record_audit_event(
        action="update",
        model_name="printing.PrintingStorageSettings",
        object_id=str(settings_obj.pk),
        actor=actor,
        old_values=old_values,
        new_values=new_values,
    )
    return settings_obj


def cleanup_abandoned_uploads() -> int:
    """Delete storage objects and mark expired for abandoned/expired ModelFile rows."""
    now = timezone.now()
    stale = ModelFile.objects.filter(
        status=ModelFile.STATUS_PENDING_UPLOAD,
        expires_at__isnull=False,
        expires_at__lte=now,
    )
    cleaned = 0
    for model_file in stale:
        try:
            delete_object(model_file.storage_key)
        except Exception:
            logger.warning(
                "Failed deleting abandoned model object %s", model_file.storage_key, exc_info=True
            )
            continue  # keep the row, so that the next run tries again
        model_file.status = ModelFile.STATUS_EXPIRED
        model_file.save(update_fields=["status", "updated_at"])
        cleaned += 1
    return cleaned


def assert_model_file_available(model_file_id: str) -> None:
    """Refuse new work on a file that was deleted after the retention period."""
    if ModelFile.objects.filter(pk=model_file_id, status=ModelFile.STATUS_EXPIRED).exists():
        raise ModelFileStateError("This 3D file is no longer stored. Upload it again.")


def _needed_model_file_ids(finished_before: datetime) -> list[uuid.UUID]:
    """Files that an open quote, an order or a print job still needs."""
    quote_model = apps.get_model("quotations", "QuoteRequest")
    job_model = apps.get_model("manufacturing", "PrintJob")
    # A finished order keeps its file for one more period: a faulty print may be made again.
    finished_order = Q(
        order__status__in=("delivered", "returned", "refunded", "cancelled"),
        order__updated_at__lte=finished_before,
    )
    quotes = quote_model.objects.exclude(status__in=("rejected", "expired")).exclude(finished_order)
    jobs = (
        job_model.objects.filter(model_file_id__isnull=False)
        .exclude(status__in=("packed", "cancelled"))
        .exclude(finished_order)
    )
    return [
        *quotes.values_list("model_file_id", flat=True),
        *jobs.values_list("model_file_id", flat=True),
    ]


def cleanup_expired_uploads() -> int:
    """Delete finished uploads after the retention period, unless something still needs them."""
    now = timezone.now()
    keep_for = timedelta(days=get_storage_settings().completed_upload_retention_days)
    due = ModelFile.objects.filter(
        status__in=(ModelFile.STATUS_UPLOADED, ModelFile.STATUS_MANUAL_REVIEW_ONLY),
        expires_at__lte=now,
    ).exclude(id__in=_needed_model_file_ids(now - keep_for))
    cleaned = 0
    for model_file in due:
        try:
            delete_object(model_file.storage_key)
        except Exception:
            logger.warning(
                "Failed deleting expired model object %s", model_file.storage_key, exc_info=True
            )
            continue  # keep the row, so that the next run tries again
        model_file.status = ModelFile.STATUS_EXPIRED
        model_file.save(update_fields=["status", "updated_at"])
        cleaned += 1
    return cleaned


def purge_old_personalised_pictures(*, older_than: timedelta) -> int:
    """Delete photos, logos and previews of personalised orders that ended before ``older_than``.

    Ended: the print job is packed or cancelled and its shop order is finished, or the design was
    never approved and nobody touched the request since. An approved design without a print job
    still waits for one, so its pictures stay.
    """
    before = timezone.now() - older_than
    jobs = apps.get_model("manufacturing", "PrintJob").objects.filter(
        personalised_order_id__isnull=False
    )
    ended_jobs = jobs.filter(status__in=("packed", "cancelled"), updated_at__lt=before).filter(
        Q(order__isnull=True)
        | Q(
            order__status__in=("delivered", "returned", "refunded", "cancelled"),
            order__updated_at__lt=before,
        )
    )
    never_approved = Q(
        personalised_order__status__in=(
            PersonalisedOrder.STATUS_SUBMITTED,
            PersonalisedOrder.STATUS_PREVIEW_UPLOADED,
            PersonalisedOrder.STATUS_REVISION_REQUESTED,
        )
    ) & ~Q(personalised_order_id__in=jobs.values("personalised_order_id"))
    return purge_file_rows(
        PersonalisedAsset.objects.filter(
            Q(personalised_order_id__in=ended_jobs.values("personalised_order_id"))
            | never_approved,
            personalised_order__updated_at__lt=before,
            created_at__lt=before,
        )
    )


def mark_analysis_failure(*, model_file_id: str, error: str) -> None:
    ModelFile.objects.filter(id=model_file_id).update(
        analysis_status=ModelFile.ANALYSIS_FAILED,
        analysis_error=error[:500],
        analyzed_at=timezone.now(),
    )


def run_model_analysis(model_file_id: str) -> str:
    """Run ClamAV malware scan and Trimesh analysis on an uploaded ModelFile."""
    model_file = ModelFile.objects.filter(id=model_file_id).first()
    if model_file is None:
        return "missing"

    if model_file.manual_review_required:
        return "manual_review_only"

    try:
        payload = read_object_bytes(model_file.storage_key)
    except FileNotFoundError:
        mark_analysis_failure(model_file_id=model_file_id, error="Model file missing from storage.")
        return ModelFile.ANALYSIS_FAILED

    try:
        scan = scan_bytes_for_malware(payload)
    except MalwareScanError as exc:
        mark_analysis_failure(model_file_id=model_file_id, error=str(exc))
        return ModelFile.ANALYSIS_FAILED

    if not scan.clean:
        try:
            delete_object(model_file.storage_key)
        except Exception:
            logger.warning(
                "Failed deleting quarantined model %s", model_file.storage_key, exc_info=True
            )
        reason = f"File rejected by malware scan ({scan.signature})."
        model_file.status = ModelFile.STATUS_REJECTED
        model_file.rejection_reason = reason[:500]
        model_file.analysis_status = ModelFile.ANALYSIS_QUARANTINED
        model_file.analysis_error = reason[:500]
        model_file.analyzed_at = timezone.now()
        model_file.save(
            update_fields=[
                "status",
                "rejection_reason",
                "analysis_status",
                "analysis_error",
                "analyzed_at",
                "updated_at",
            ]
        )
        record_audit_event(  # transaction-ok: the quarantine must stay on record
            action="quarantine_upload",
            model_name="printing.ModelFile",
            object_id=str(model_file.id),
            new_values={"status": model_file.status, "signature": scan.signature},
        )
        return ModelFile.ANALYSIS_QUARANTINED

    try:
        result = analyze_mesh_payload(payload=payload, file_format=model_file.format)
    except MeshAnalysisError as exc:
        mark_analysis_failure(model_file_id=model_file_id, error=str(exc))
        return ModelFile.ANALYSIS_FAILED
    except Exception as exc:
        logger.exception("Unexpected mesh analysis error for %s", model_file_id)
        mark_analysis_failure(
            model_file_id=model_file_id,
            error=f"Unexpected analysis failure: {type(exc).__name__}",
        )
        return ModelFile.ANALYSIS_FAILED

    has_warnings = bool(result.get("warnings"))
    analysis_status = ModelFile.ANALYSIS_WARNING if has_warnings else ModelFile.ANALYSIS_OK
    model_file.analysis_status = analysis_status
    model_file.analysis_result = result
    model_file.analysis_error = ""
    model_file.analyzed_at = timezone.now()
    model_file.save(
        update_fields=[
            "analysis_status",
            "analysis_result",
            "analysis_error",
            "analyzed_at",
            "updated_at",
        ]
    )
    return analysis_status


def list_printer_profiles() -> list[PrinterProfile]:
    return list(PrinterProfile.objects.all().order_by("name"))


@transaction.atomic
def create_printer_profile(*, actor: Any, data: dict[str, Any]) -> PrinterProfile:
    printer = PrinterProfile.objects.create(**data)
    record_audit_event(
        action="create",
        model_name="printing.PrinterProfile",
        object_id=str(printer.pk),
        actor=actor,
        new_values={"name": printer.name},
    )
    return printer


@transaction.atomic
def update_printer_profile(
    *,
    printer: PrinterProfile,
    actor: Any,
    data: dict[str, Any],
) -> PrinterProfile:
    old_values = {
        "name": printer.name,
        "build_volume_x_mm": printer.build_volume_x_mm,
        "build_volume_y_mm": printer.build_volume_y_mm,
        "build_volume_z_mm": printer.build_volume_z_mm,
        "is_active": printer.is_active,
    }
    for key, val in data.items():
        setattr(printer, key, val)
    printer.save()
    new_values = {
        "name": printer.name,
        "build_volume_x_mm": printer.build_volume_x_mm,
        "build_volume_y_mm": printer.build_volume_y_mm,
        "build_volume_z_mm": printer.build_volume_z_mm,
        "is_active": printer.is_active,
    }
    record_audit_event(
        action="update",
        model_name="printing.PrinterProfile",
        object_id=str(printer.pk),
        actor=actor,
        old_values=old_values,
        new_values=new_values,
    )
    return printer


def get_active_print_options() -> dict[str, Any]:
    """Return active admin-managed print options and configured printer build volumes."""
    return {
        "materials": list(
            PrintMaterial.objects.filter(is_active=True).order_by("sort_order", "name")
        ),
        "colors": list(
            PrintColor.objects.filter(is_active=True)
            .prefetch_related("materials")
            .order_by("sort_order", "name")
        ),
        "layer_heights": list(
            PrintLayerHeight.objects.filter(is_active=True)
            .prefetch_related("materials")
            .order_by("sort_order", "height_mm")
        ),
        "infill_options": list(
            PrintInfillOption.objects.filter(is_active=True)
            .prefetch_related("materials")
            .order_by("sort_order", "percentage")
        ),
        "finish_options": list(
            PrintFinishOption.objects.filter(is_active=True)
            .prefetch_related("materials")
            .order_by("sort_order", "name")
        ),
        "delivery_options": list(
            PrintDeliveryOption.objects.filter(is_active=True).order_by("sort_order", "name")
        ),
        "printers": list(
            PrinterProfile.objects.filter(
                is_active=True,
                build_volume_x_mm__gt=0,
                build_volume_y_mm__gt=0,
                build_volume_z_mm__gt=0,
            ).order_by("name")
        ),
    }


@transaction.atomic
def configure_model_file(
    *,
    model_file: ModelFile,
    user: Any,
    session_key: str,
    data: dict[str, Any],
) -> ModelConfiguration:
    """Validate material compatibility, scale dimensions, and persist ModelConfiguration."""
    assert_model_file_access(model_file, user=user, session_key=session_key)
    if model_file.status not in (ModelFile.STATUS_UPLOADED, ModelFile.STATUS_MANUAL_REVIEW_ONLY):
        raise ModelFileStateError("Model file must be uploaded before configuring.")
    if model_file.analysis_status in (ModelFile.ANALYSIS_FAILED, ModelFile.ANALYSIS_QUARANTINED):
        raise ModelFileStateError("Cannot configure a failed or quarantined model file.")

    material = PrintMaterial.objects.filter(id=data["material_id"], is_active=True).first()
    if material is None:
        raise ModelFileValidationError("Selected material is not available.")

    color = PrintColor.objects.filter(
        id=data["color_id"],
        is_active=True,
        materials=material,
    ).first()
    if color is None:
        raise ModelFileValidationError("Selected colour is not compatible with this material.")

    layer_height = PrintLayerHeight.objects.filter(
        id=data["layer_height_id"],
        is_active=True,
        materials=material,
    ).first()
    if layer_height is None:
        raise ModelFileValidationError(
            "Selected layer height is not compatible with this material."
        )

    infill = PrintInfillOption.objects.filter(
        id=data["infill_id"],
        is_active=True,
        materials=material,
    ).first()
    if infill is None:
        raise ModelFileValidationError("Selected infill is not compatible with this material.")

    finish = PrintFinishOption.objects.filter(
        id=data["finish_id"],
        is_active=True,
        materials=material,
    ).first()
    if finish is None:
        raise ModelFileValidationError("Selected finish is not compatible with this material.")

    delivery_option = PrintDeliveryOption.objects.filter(
        id=data["delivery_option_id"],
        is_active=True,
    ).first()
    if delivery_option is None:
        raise ModelFileValidationError("Selected delivery option is not available.")

    supports_enabled = bool(data.get("supports_enabled", False))
    if supports_enabled and not material.supports_allowed:
        raise ModelFileValidationError("Supports are not supported for the selected material.")

    scale_percent = Decimal(str(data.get("scale_percent", "100")))
    scale_factor = float(scale_percent) / 100.0
    bbox = (model_file.analysis_result or {}).get("bounding_box_mm")
    scaled_dims: dict[str, float] = {}
    fits_any = True
    if isinstance(bbox, dict) and {"x", "y", "z"}.issubset(bbox.keys()):
        sx = round(float(bbox["x"]) * scale_factor, 4)
        sy = round(float(bbox["y"]) * scale_factor, 4)
        sz = round(float(bbox["z"]) * scale_factor, 4)
        scaled_dims = {"x": sx, "y": sy, "z": sz}
        printers = list(
            PrinterProfile.objects.filter(
                is_active=True,
                build_volume_x_mm__gt=0,
                build_volume_y_mm__gt=0,
                build_volume_z_mm__gt=0,
            )
        )
        if printers:
            fits_any = any(fits_printer((sx, sy, sz), p) for p in printers)

    config = ModelConfiguration.objects.create(
        model_file=model_file,
        material=material,
        color=color,
        layer_height=layer_height,
        infill=infill,
        finish=finish,
        delivery_option=delivery_option,
        supports_enabled=supports_enabled,
        quantity=int(data.get("quantity", 1)),
        scale_percent=scale_percent,
        scaled_dimensions_mm=scaled_dims,
        fits_any_printer=fits_any,
        notes=str(data.get("notes", "")).strip(),
    )
    record_audit_event(
        action="configure_model",
        model_name="printing.ModelConfiguration",
        object_id=str(config.id),
        actor=user,
        new_values={
            "model_file_id": str(model_file.id),
            "material": material.name,
            "scale_percent": str(scale_percent),
            "quantity": config.quantity,
            "fits_any_printer": fits_any,
        },
    )
    return config


def get_configuration_pricing_context(
    *,
    configuration_id: str,
    user: Any = None,
    session_key: str = "",
) -> dict[str, Any]:
    """Return modular-monolith-safe configuration & volume data for pricing."""
    config = (
        ModelConfiguration.objects.select_related(
            "model_file",
            "material",
            "infill",
            "finish",
        )
        .filter(id=configuration_id)
        .first()
    )
    if config is None:
        raise ModelFileStateError("Model configuration not found.")
    if user is not None or session_key:
        assert_model_file_access(config.model_file, user=user, session_key=session_key)

    analysis = config.model_file.analysis_result or {}
    base_volume_cm3 = Decimal(str(analysis.get("volume_cm3", "0")))
    scale_factor = Decimal(str(config.scale_percent)) / Decimal("100")
    scaled_volume_cm3 = (base_volume_cm3 * (scale_factor**3)).quantize(Decimal("0.0001"))

    return {
        "configuration_id": str(config.id),
        "model_file_id": str(config.model_file_id),
        "material_code": config.material.code,
        "material_name": config.material.name,
        "finish_name": config.finish.name,
        "infill_percent": config.infill.percentage,
        "quantity": config.quantity,
        "volume_cm3": scaled_volume_cm3,
    }


def assert_personalised_order_access(order: PersonalisedOrder, *, user: Any) -> None:
    if user is None or not getattr(user, "is_authenticated", False):
        raise ModelFilePermissionError("Authentication required.")
    if order.customer_id == user.pk:
        return
    if has_permission(user, "accounts.manage_quotation"):
        return
    raise ModelFilePermissionError("You do not have permission to access this personalised order.")


@transaction.atomic
def create_personalised_order(
    *,
    user: Any,
    product_type_code: str,
    custom_text: str = "",
    option_values: dict[str, Any] | None = None,
) -> PersonalisedOrder:
    ptype = PersonalisedProductType.objects.filter(code=product_type_code, is_active=True).first()
    if ptype is None:
        raise ModelFileValidationError("Invalid or inactive personalised product type.")

    order = PersonalisedOrder.objects.create(
        customer=user,
        product_type=ptype,
        custom_text=custom_text.strip(),
        option_values=option_values or {},
        status=PersonalisedOrder.STATUS_SUBMITTED,
    )
    DesignRevision.objects.create(
        personalised_order=order,
        revision_number=1,
        actor=user,
        action="submitted",
        notes="Personalised order submitted.",
    )
    record_audit_event(
        action="create",
        model_name="printing.PersonalisedOrder",
        object_id=str(order.id),
        actor=user,
        new_values={"order_number": order.order_number, "product_type": ptype.code},
    )
    return order


@transaction.atomic
def upload_personalised_asset(
    *,
    order: PersonalisedOrder,
    user: Any,
    role: str,
    original_name: str,
    payload: bytes,
) -> PersonalisedAsset:
    assert_personalised_order_access(order, user=user)
    if role != PersonalisedAsset.ROLE_STAFF_PREVIEW and order.customer_id != user.pk:
        raise ModelFilePermissionError("Only the order owner can upload customer assets.")

    mime_type = validate_image_asset(
        original_name=original_name,
        payload=payload,
        max_size_bytes=MAX_PERSONALISED_IMAGE_BYTES,
    )
    check_customer_file(payload)

    asset_id = uuid.uuid4()
    _, ext = os.path.splitext(os.path.basename(original_name).lower())
    storage_key = f"printing/personalised/{order.id}/{asset_id}{ext}"
    save_private_object(storage_key, payload, content_type=mime_type)
    sha256_hex = hashlib.sha256(payload).hexdigest()

    asset = PersonalisedAsset.objects.create(
        id=asset_id,
        personalised_order=order,
        uploaded_by=user,
        role=role,
        original_name=os.path.basename(original_name),
        mime_type=mime_type,
        size_bytes=len(payload),
        storage_key=storage_key,
        checksum_sha256=sha256_hex,
    )
    return asset


@transaction.atomic
def upload_staff_design_preview(
    *,
    order: PersonalisedOrder,
    staff_user: Any,
    original_name: str,
    payload: bytes,
    notes: str = "",
) -> PersonalisedOrder:
    asset = upload_personalised_asset(
        order=order,
        user=staff_user,
        role=PersonalisedAsset.ROLE_STAFF_PREVIEW,
        original_name=original_name,
        payload=payload,
    )
    next_rev = order.revisions.count() + 1
    PersonalisedOrder.objects.filter(pk=order.pk).update(
        status=PersonalisedOrder.STATUS_PREVIEW_UPLOADED,
        updated_at=timezone.now(),
    )
    order.refresh_from_db()
    DesignRevision.objects.create(
        personalised_order=order,
        revision_number=next_rev,
        actor=staff_user,
        action="preview_uploaded",
        notes=notes.strip(),
        preview_asset=asset,
    )
    record_audit_event(
        action="upload_preview",
        model_name="printing.PersonalisedOrder",
        object_id=str(order.id),
        actor=staff_user,
        new_values={"revision": next_rev, "asset_id": str(asset.id)},
    )
    return order


@transaction.atomic
def approve_personalised_design(
    *, order: PersonalisedOrder, user: Any, notes: str = ""
) -> PersonalisedOrder:
    assert_personalised_order_access(order, user=user)
    if order.customer_id != user.pk:
        raise ModelFilePermissionError("Only the order owner can approve the design.")
    if order.status != PersonalisedOrder.STATUS_PREVIEW_UPLOADED:
        raise ModelFileStateError("A staff preview must be uploaded before design approval.")

    next_rev = order.revisions.count() + 1
    now = timezone.now()
    PersonalisedOrder.objects.filter(pk=order.pk).update(
        status=PersonalisedOrder.STATUS_APPROVED,
        approved_at=now,
        updated_at=now,
    )
    order.refresh_from_db()
    DesignRevision.objects.create(
        personalised_order=order,
        revision_number=next_rev,
        actor=user,
        action="approved",
        notes=notes.strip() or "Customer approved design.",
    )
    record_audit_event(
        action="approve_design",
        model_name="printing.PersonalisedOrder",
        object_id=str(order.id),
        actor=user,
        new_values={"status": order.status},
    )
    return order


@transaction.atomic
def request_personalised_revision(
    *,
    order: PersonalisedOrder,
    user: Any,
    notes: str,
) -> PersonalisedOrder:
    assert_personalised_order_access(order, user=user)
    if order.customer_id != user.pk:
        raise ModelFilePermissionError("Only the order owner can request a design revision.")
    if order.status != PersonalisedOrder.STATUS_PREVIEW_UPLOADED:
        raise ModelFileStateError("Revisions can only be requested after a preview is uploaded.")

    next_rev = order.revisions.count() + 1
    PersonalisedOrder.objects.filter(pk=order.pk).update(
        status=PersonalisedOrder.STATUS_REVISION_REQUESTED,
        updated_at=timezone.now(),
    )
    order.refresh_from_db()
    DesignRevision.objects.create(
        personalised_order=order,
        revision_number=next_rev,
        actor=user,
        action="revision_requested",
        notes=notes.strip(),
    )
    return order


@transaction.atomic
def start_personalised_production(
    *, order: PersonalisedOrder, staff_user: Any
) -> PersonalisedOrder:
    if order.status != PersonalisedOrder.STATUS_APPROVED:
        raise ModelFileStateError(
            "Personalised order cannot enter production before customer design approval."
        )
    next_rev = order.revisions.count() + 1
    PersonalisedOrder.objects.filter(pk=order.pk).update(
        status=PersonalisedOrder.STATUS_IN_PRODUCTION,
        updated_at=timezone.now(),
    )
    order.refresh_from_db()
    DesignRevision.objects.create(
        personalised_order=order,
        revision_number=next_rev,
        actor=staff_user,
        action="production_started",
        notes="Manufacturing started after design approval.",
    )
    record_audit_event(
        action="start_production",
        model_name="printing.PersonalisedOrder",
        object_id=str(order.id),
        actor=staff_user,
        new_values={"status": order.status},
    )
    return order


def get_personalised_asset_download_url(
    *,
    asset: PersonalisedAsset,
    user: Any,
) -> dict[str, Any]:
    assert_personalised_order_access(asset.personalised_order, user=user)
    if not is_cloudinary_configured():
        return {
            "download_url": reverse("printing-personalised-asset-download", args=[asset.id]),
            "expires_in": None,
        }
    storage_settings = get_storage_settings()
    url = generate_download_url(
        model_file_id=str(asset.id),
        storage_key=asset.storage_key,
        original_name=asset.original_name,
        expires_in=storage_settings.signed_url_expiry_seconds,
    )
    return {"download_url": url, "expires_in": storage_settings.signed_url_expiry_seconds}


def get_configuration_full_snapshot(configuration_id: str) -> dict[str, Any]:
    """Return full print configuration snapshot for manufacturing PrintJob creation."""
    config = (
        ModelConfiguration.objects.select_related(
            "model_file",
            "material",
            "color",
            "layer_height",
            "infill",
            "finish",
            "delivery_option",
        )
        .filter(id=configuration_id)
        .first()
    )
    if config is None:
        raise ModelFileStateError("Model configuration not found.")

    return {
        "configuration_id": str(config.id),
        "model_file_id": str(config.model_file_id),
        "material_code": config.material.code,
        "color_name": config.color.name,
        "layer_height_mm": str(config.layer_height.height_mm),
        "infill_percent": config.infill.percentage,
        "finish_name": config.finish.name,
        "supports_enabled": config.supports_enabled,
        "quantity": config.quantity,
        "scale_percent": str(config.scale_percent),
        "scaled_dimensions_mm": config.scaled_dimensions_mm,
        "delivery_code": config.delivery_option.code,
    }


def get_approved_personalised_order_context(personalised_order_id: str) -> dict[str, Any]:
    """Return context for an approved 3F PersonalisedOrder, or raise if not approved."""
    p_obj = (
        PersonalisedOrder.objects.select_related("product_type")
        .filter(id=personalised_order_id)
        .first()
    )
    if p_obj is None:
        raise ModelFileStateError("Personalised order not found.")
    if p_obj.status not in (
        PersonalisedOrder.STATUS_APPROVED,
        PersonalisedOrder.STATUS_IN_PRODUCTION,
    ):
        raise ModelFileStateError(
            "Personalised order cannot enter manufacturing queue before design approval."
        )
    return {
        "personalised_order_id": str(p_obj.id),
        "order_number": p_obj.order_number,
        "product_type_code": p_obj.product_type.code,
        "custom_text": p_obj.custom_text,
        "option_values": p_obj.option_values,
    }


def check_customer_file(payload: bytes) -> None:
    """Refuse malware in a file that staff will open."""
    try:
        scan = scan_bytes_for_malware(payload)
    except MalwareScanError as exc:
        logger.error("Malware scan did not run: %s", exc)
        raise StorageUnavailableError(
            "Files cannot be checked right now. Please try again in a few minutes."
        ) from exc
    if not scan.clean:
        raise ModelFileValidationError(f"File rejected by malware scan ({scan.signature}).")


def save_failure_photo_asset(*, job_id: str, original_name: str, payload: bytes) -> str:
    """Validate and privately store a manufacturing failure photo; return storage key."""
    mime_type = validate_image_asset(original_name=original_name, payload=payload)
    _, ext = os.path.splitext(os.path.basename(original_name).lower())
    storage_key = f"manufacturing/failures/{job_id}/{uuid.uuid4()}{ext}"
    save_private_object(storage_key, payload, content_type=mime_type)
    return storage_key
