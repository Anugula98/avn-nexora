from __future__ import annotations

import hashlib
import ipaddress
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import cloudinary
import cloudinary.uploader
import cloudinary.utils
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Sum

from audit.services import record_audit_event
from catalog.models import Brand, Category, Product, ProductVariant
from common.media_service import MediaService
from common.upload_checks import UploadRejectedError, check_pdf, check_picture, is_private_folder
from media_master.library import main_link
from media_master.models import (
    BrandMedia,
    CategoryMedia,
    MediaAsset,
    MediaFolder,
    MediaLink,
    MediaTransformation,
    MediaUploadHistory,
    ProductMedia,
    VariantMedia,
)

PUBLIC_ALLOWED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".avif",
    ".svg",
    ".mp4",
    ".webm",
    ".pdf",
}
CUSTOMER_3D_ALLOWED_EXTENSIONS = {
    ".stl",
    ".3mf",
    ".obj",
    ".step",
    ".stp",
    ".jpg",
    ".jpeg",
    ".png",
    ".pdf",
}
MAX_IMAGE_BYTES = 25 * 1024 * 1024
MAX_VIDEO_BYTES = 100 * 1024 * 1024
MAX_CUSTOMER_3D_BYTES = 50 * 1024 * 1024


def configure_cloudinary() -> dict[str, str]:
    cloud_name = getattr(settings, "CLOUDINARY_CLOUD_NAME", "")
    api_key = getattr(settings, "CLOUDINARY_API_KEY", "")
    api_secret = getattr(settings, "CLOUDINARY_API_SECRET", "")
    if not (cloud_name and api_key and api_secret):
        raise ValidationError(
            "Cloudinary credentials (CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, "
            "CLOUDINARY_API_SECRET) are not configured."
        )
    cloudinary.config(
        cloud_name=cloud_name,
        api_key=api_key,
        api_secret=api_secret,
        secure=True,
    )
    return {
        "cloud_name": cloud_name,
        "api_key": api_key,
        "api_secret": api_secret,
    }


def validate_upload_file(
    filename: str,
    file_size_bytes: int,
    *,
    resource_type: str = "image",
    allow_customer_3d: bool = False,
) -> str:
    ext = Path(filename).suffix.lower()
    allowed = CUSTOMER_3D_ALLOWED_EXTENSIONS if allow_customer_3d else PUBLIC_ALLOWED_EXTENSIONS
    if ext not in allowed:
        raise ValidationError(f"Unsupported file extension '{ext}'.")
    if file_size_bytes <= 0:
        raise ValidationError("Uploaded file cannot be empty.")
    limit = (
        MAX_CUSTOMER_3D_BYTES
        if allow_customer_3d
        else (MAX_VIDEO_BYTES if resource_type == "video" else MAX_IMAGE_BYTES)
    )
    if file_size_bytes > limit:
        raise ValidationError(f"File exceeds maximum allowed size ({limit} bytes).")
    return ext


def validate_remote_url(url: str, *, require_allowed_cloudinary_domain: bool = False) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValidationError("Remote URL must use HTTPS and include a valid hostname.")
    host = parsed.hostname or ""
    if host.lower() in {"localhost", "127.0.0.1", "::1"}:
        raise ValidationError("Localhost URLs are blocked by SSRF policy.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValidationError("Private or internal IP addresses are blocked by SSRF policy.")
    except ValueError:
        pass
    if require_allowed_cloudinary_domain:
        allowed_domains = getattr(settings, "CLOUDINARY_ALLOWED_DOMAINS", ["res.cloudinary.com"])
        if host.lower() not in allowed_domains:
            raise ValidationError(f"Domain '{host}' is not in CLOUDINARY_ALLOWED_DOMAINS.")
    return url.strip()


def refuse_public_file_in_private_folder(folder_path: str, delivery_type: str) -> None:
    if is_private_folder(folder_path) and delivery_type == MediaAsset.DELIVERY_UPLOAD:
        raise ValidationError("A private folder cannot hold public files.")


def validate_upload_content(filename: str, content: bytes) -> None:
    """The content must match the extension (videos and SVG are checked by name only)."""
    ext = Path(filename).suffix.lower()
    try:
        if ext == ".pdf":
            check_pdf(content)
        elif ext in {".jpg", ".jpeg", ".png", ".webp", ".avif"}:
            check_picture(content, max_bytes=MAX_IMAGE_BYTES)
    except UploadRejectedError as exc:
        raise ValidationError(str(exc)) from exc


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def generate_signed_upload_params(
    *,
    folder_path: str,
    resource_type: str = "image",
    public_id: str | None = None,
    delivery_type: str = "upload",
) -> dict[str, Any]:
    refuse_public_file_in_private_folder(folder_path, delivery_type)
    cfg = configure_cloudinary()
    timestamp = int(time.time())
    params: dict[str, Any] = {
        "timestamp": timestamp,
        "folder": folder_path.rstrip("/"),
        "type": delivery_type,
    }
    if public_id:
        params["public_id"] = public_id
    signature = cloudinary.utils.api_sign_request(params, cfg["api_secret"])
    return {
        "cloud_name": cfg["cloud_name"],
        "api_key": cfg["api_key"],
        "timestamp": timestamp,
        "signature": signature,
        "folder": params["folder"],
        "resource_type": resource_type,
        "type": delivery_type,
        "public_id": public_id or "",
    }


def verify_cloudinary_webhook_signature(
    body_bytes: bytes, timestamp: str, signature: str
) -> bool:
    api_secret = getattr(settings, "CLOUDINARY_API_SECRET", "")
    if not api_secret or not timestamp or not signature:
        return False
    payload = body_bytes + timestamp.encode("utf-8") + api_secret.encode("utf-8")
    expected = hashlib.sha1(payload, usedforsecurity=False).hexdigest()  # noqa: S324
    return expected == signature


@transaction.atomic
def register_existing_asset(
    *,
    asset_code: str,
    name: str,
    public_id: str,
    secure_url: str,
    cloudinary_asset_id: str | None = None,
    folder: MediaFolder | None = None,
    resource_type: str = MediaAsset.RESOURCE_IMAGE,
    delivery_type: str = MediaAsset.DELIVERY_UPLOAD,
    checksum: str = "",
    actor: Any = None,
    **extra: Any,
) -> MediaAsset:
    if secure_url:
        validate_remote_url(secure_url, require_allowed_cloudinary_domain=True)
    if cloudinary_asset_id and MediaAsset.objects.filter(
        cloudinary_asset_id=cloudinary_asset_id
    ).exists():
        raise ValidationError(
            f"Duplicate asset: cloudinary_asset_id '{cloudinary_asset_id}' already exists."
        )
    if checksum and MediaAsset.objects.filter(checksum=checksum, is_active=True).exists():
        raise ValidationError(f"Duplicate asset detected for checksum '{checksum}'.")

    asset = MediaAsset.objects.create(
        asset_code=asset_code,
        name=name,
        folder=folder,
        provider=MediaAsset.PROVIDER_CLOUDINARY,
        cloudinary_asset_id=cloudinary_asset_id or None,
        public_id=public_id,
        secure_url=secure_url,
        resource_type=resource_type,
        delivery_type=delivery_type,
        checksum=checksum,
        upload_status=MediaAsset.UPLOAD_UPLOADED,
        uploaded_by=actor if getattr(actor, "is_authenticated", False) else None,
        **extra,
    )
    MediaUploadHistory.objects.create(
        media_asset=asset,
        operation=MediaUploadHistory.OP_REGISTER,
        new_public_id=public_id,
        status=MediaUploadHistory.STATUS_SUCCESS,
        performed_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    return asset


def upload_asset_to_cloudinary(
    *,
    file_obj: Any,
    asset_code: str,
    name: str,
    folder: MediaFolder | None = None,
    resource_type: str = MediaAsset.RESOURCE_IMAGE,
    delivery_type: str = MediaAsset.DELIVERY_UPLOAD,
    actor: Any = None,
) -> MediaAsset:
    configure_cloudinary()
    raw_bytes = file_obj.read()
    validate_upload_file(file_obj.name, len(raw_bytes), resource_type=resource_type)
    validate_upload_content(file_obj.name, raw_bytes)
    checksum = compute_sha256(raw_bytes)
    if MediaAsset.objects.filter(checksum=checksum, is_active=True).exists():
        raise ValidationError(f"Duplicate file content detected (checksum {checksum[:12]}...).")

    folder_path = folder.folder_path.rstrip("/") if folder else "avn-nexora/website/uploads"
    refuse_public_file_in_private_folder(folder_path, delivery_type)
    try:
        result = cloudinary.uploader.upload(
            raw_bytes,
            folder=folder_path,
            public_id=asset_code,
            resource_type=resource_type,
            type=delivery_type,
            overwrite=False,
            timeout=MediaService.UPLOAD_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        raise ValidationError("Cloudinary did not accept the upload. Please try again.") from exc
    public_id = str(result.get("public_id", ""))
    try:
        with transaction.atomic():
            asset = MediaAsset.objects.create(
                asset_code=asset_code,
                name=name,
                folder=folder,
                provider=MediaAsset.PROVIDER_CLOUDINARY,
                cloudinary_asset_id=result.get("asset_id") or None,
                public_id=public_id,
                secure_url=str(result.get("secure_url", "")),
                resource_type=resource_type,
                delivery_type=delivery_type,
                version=str(result.get("version", "")),
                format=str(result.get("format", "")),
                width=result.get("width"),
                height=result.get("height"),
                file_size_bytes=result.get("bytes") or len(raw_bytes),
                checksum=checksum,
                original_filename=Path(file_obj.name).name,
                upload_status=MediaAsset.UPLOAD_UPLOADED,
                uploaded_by=actor if getattr(actor, "is_authenticated", False) else None,
            )
            MediaUploadHistory.objects.create(
                media_asset=asset,
                operation=MediaUploadHistory.OP_UPLOAD,
                new_public_id=public_id,
                status=MediaUploadHistory.STATUS_SUCCESS,
                performed_by=actor if getattr(actor, "is_authenticated", False) else None,
            )
            return asset
    except Exception:
        # Compensating rollback if DB persistence fails after Cloudinary upload succeeded
        if public_id:
            cloudinary.uploader.destroy(public_id, resource_type=resource_type, invalidate=True)
        raise


@transaction.atomic
def safe_delete_asset(
    asset: MediaAsset, *, actor: Any = None, destroy_remote: bool = False
) -> None:
    in_use = MediaLink.objects.filter(media_asset=asset, is_active=True).exists()
    if in_use:
        raise ValidationError(
            f"Cannot delete media asset '{asset.asset_code}' while active catalogue mappings exist."
        )
    prev_pid = asset.public_id
    if destroy_remote and prev_pid and asset.provider == MediaAsset.PROVIDER_CLOUDINARY:
        configure_cloudinary()
        cloudinary.uploader.destroy(prev_pid, resource_type=asset.resource_type, invalidate=True)
    asset.is_active = False
    asset.upload_status = MediaAsset.UPLOAD_DELETED
    asset.save(update_fields=["is_active", "upload_status", "updated_at"])
    MediaUploadHistory.objects.create(
        media_asset=asset,
        operation=MediaUploadHistory.OP_DELETE,
        previous_public_id=prev_pid,
        status=MediaUploadHistory.STATUS_SUCCESS,
        performed_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    record_audit_event(
        action="delete",
        model_name="media_master.MediaAsset",
        object_id=str(asset.pk),
        actor=actor,
        old_values={"public_id": prev_pid},
    )


def build_transformed_url(asset: MediaAsset, transformation: MediaTransformation | None) -> str:
    if not asset.secure_url:
        return ""
    if not transformation or asset.provider != MediaAsset.PROVIDER_CLOUDINARY:
        return asset.secure_url
    parts: list[str] = []
    if transformation.width:
        parts.append(f"w_{transformation.width}")
    if transformation.height:
        parts.append(f"h_{transformation.height}")
    if transformation.crop_mode:
        parts.append(f"c_{transformation.crop_mode}")
    if transformation.gravity:
        parts.append(f"g_{transformation.gravity}")
    if transformation.quality:
        parts.append(f"q_{transformation.quality}")
    if transformation.output_format:
        parts.append(f"f_{transformation.output_format}")
    if transformation.device_pixel_ratio:
        parts.append(f"dpr_{transformation.device_pixel_ratio}")
    if not parts:
        return asset.secure_url
    marker = "/upload/"
    if marker in asset.secure_url:
        prefix, rest = asset.secure_url.split(marker, 1)
        return f"{prefix}{marker}{','.join(parts)}/{rest}"
    return asset.secure_url


def resolve_variant_image(
    variant_id: int, *, transformation_code: str = "product-detail"
) -> dict[str, Any]:
    """Resolve image with priority: variant -> product -> category -> website placeholder."""
    variant = ProductVariant.objects.select_related("product", "product__category").filter(
        pk=variant_id
    ).first()
    if variant is None:
        raise ValidationError(f"Variant {variant_id} not found.")

    preset = MediaTransformation.objects.filter(code=transformation_code, is_active=True).first()

    for source, generic, name, target in (
        ("variant", False, f"{variant.product.name} - {variant.title}", {"variant": variant}),
        (
            "product_fallback",
            True,
            variant.product.name,
            {"media_type": MediaLink.TYPE_PRODUCT, "product": variant.product},
        ),
        (
            "category_placeholder",
            True,
            variant.product.category.name,
            {"category": variant.product.category},
        ),
    ):
        link = main_link(**target)
        if link is not None:
            return {
                "variant_id": variant.pk,
                "sku": variant.sku,
                "source": source,
                "is_generic_illustration": generic,
                "asset_code": link.media_asset.asset_code,
                "url": build_transformed_url(link.media_asset, preset),
                "alt_text": link.alt_text or link.media_asset.alt_text or name,
            }

    placeholder = MediaAsset.objects.filter(
        folder__code="website-placeholders", is_active=True
    ).first()
    return {
        "variant_id": variant.pk,
        "sku": variant.sku,
        "source": "website_placeholder" if placeholder else "none",
        "is_generic_illustration": True,
        "asset_code": placeholder.asset_code if placeholder else "",
        "url": build_transformed_url(placeholder, preset) if placeholder else "",
        "alt_text": variant.product.name,
    }


def get_media_reports() -> dict[str, Any]:
    total_products = Product.objects.count()
    products_with_primary = (
        ProductMedia.objects.filter(is_primary=True, is_active=True)
        .values("product_id")
        .distinct()
        .count()
    )
    total_variants = ProductVariant.objects.count()
    variants_with_primary = (
        VariantMedia.objects.filter(is_primary=True, is_active=True)
        .values("variant_id")
        .distinct()
        .count()
    )
    total_categories = Category.objects.count()
    categories_with_media = (
        CategoryMedia.objects.filter(is_active=True).values("category_id").distinct().count()
    )
    total_brands = Brand.objects.count()
    brands_with_media = (
        BrandMedia.objects.filter(is_active=True).values("brand_id").distinct().count()
    )

    duplicate_checksums = list(
        MediaAsset.objects.exclude(checksum="")
        .values("checksum")
        .annotate(c=Count("id"))
        .filter(c__gt=1)
    )
    unused_assets = (
        MediaAsset.objects.filter(
            is_active=True,
            product_mappings__isnull=True,
            variant_mappings__isnull=True,
            category_mappings__isnull=True,
            brand_mappings__isnull=True,
        )
        .distinct()
        .count()
    )
    storage_sum = MediaAsset.objects.filter(is_active=True).aggregate(
        total=Sum("file_size_bytes")
    )["total"]
    return {
        "total_assets": MediaAsset.objects.filter(is_active=True).count(),
        "total_storage_bytes": int(storage_sum or 0),
        "products_total": total_products,
        "products_with_primary_media": products_with_primary,
        "products_missing_primary_media": max(0, total_products - products_with_primary),
        "variants_total": total_variants,
        "variants_with_primary_media": variants_with_primary,
        "variants_missing_primary_media": max(0, total_variants - variants_with_primary),
        "categories_total": total_categories,
        "categories_with_media": categories_with_media,
        "brands_total": total_brands,
        "brands_with_media": brands_with_media,
        "duplicate_checksum_groups": len(duplicate_checksums),
        "unused_assets_count": unused_assets,
        "pending_rights_verification": MediaAsset.objects.filter(
            is_active=True, usage_rights_status=MediaAsset.RIGHTS_PENDING
        ).count(),
        "failed_uploads": MediaAsset.objects.filter(
            upload_status=MediaAsset.UPLOAD_FAILED
        ).count(),
        "large_files_over_10mb": MediaAsset.objects.filter(
            is_active=True, file_size_bytes__gt=10 * 1024 * 1024
        ).count(),
    }
