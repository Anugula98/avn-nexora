from __future__ import annotations

import csv
import io
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from catalog.models import Brand, Category, Product, ProductVariant
from media_master import services
from media_master.models import (
    MediaAsset,
    MediaLink,
)

VALID_MEDIA_CSV_TYPES = {
    "media_assets",
    "product_media",
    "variant_media",
    "category_media",
    "brand_media",
}


# CSV type -> (MediaLink field, CSV column, lookup field on the target)
_LINK_TARGETS = {
    "product_media": ("product", "product_slug", "slug"),
    "variant_media": ("variant", "variant_sku", "sku"),
    "category_media": ("category", "category_slug", "slug"),
    "brand_media": ("brand", "brand_slug", "slug"),
}
_LINK_MODELS: dict[str, Any] = {
    "product": Product,
    "variant": ProductVariant,
    "category": Category,
    "brand": Brand,
}


def _bool(val: str | None, default: bool = True) -> bool:
    if val is None or val.strip() == "":
        return default
    return val.strip().lower() in {"1", "true", "yes", "y"}


def _int(val: str | None, default: int | None = None) -> int | None:
    if val is None or val.strip() == "":
        return default
    return int(val.strip())


def import_media_csv_text(dataset_type: str, csv_text: str) -> tuple[int, list[str]]:
    if dataset_type not in VALID_MEDIA_CSV_TYPES:
        raise ValidationError(f"Unsupported dataset type: {dataset_type}")

    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    processed = 0
    errors: list[str] = []

    for idx, raw in enumerate(reader, start=2):
        row = {k.strip(): (v.strip() if isinstance(v, str) else "") for k, v in raw.items() if k}
        try:
            with transaction.atomic():  # a bad row must not break the ones after it
                if dataset_type == "media_assets":
                    secure_url = row.get("secure_url", "")
                    if secure_url:
                        services.validate_remote_url(
                            secure_url,
                            require_allowed_cloudinary_domain=(
                                row.get("provider", MediaAsset.PROVIDER_CLOUDINARY)
                                == MediaAsset.PROVIDER_CLOUDINARY
                            ),
                        )
                    MediaAsset.objects.update_or_create(
                        asset_code=row["asset_code"],
                        defaults={
                            "name": row["name"],
                            "provider": row.get("provider") or MediaAsset.PROVIDER_CLOUDINARY,
                            "cloudinary_asset_id": row.get("cloudinary_asset_id") or None,
                            "public_id": row.get("public_id", ""),
                            "secure_url": secure_url,
                            "resource_type": row.get("resource_type") or MediaAsset.RESOURCE_IMAGE,
                            "delivery_type": row.get("delivery_type") or MediaAsset.DELIVERY_UPLOAD,
                            "format": row.get("format", ""),
                            "width": _int(row.get("width")),
                            "height": _int(row.get("height")),
                            "checksum": row.get("checksum", ""),
                            "alt_text": row.get("alt_text", ""),
                            "title": row.get("title", ""),
                            "copyright_owner": row.get("copyright_owner", ""),
                            "license_type": row.get("license_type", ""),
                            "usage_rights_status": (
                                row.get("usage_rights_status") or MediaAsset.RIGHTS_PENDING
                            ),
                            "upload_status": row.get("upload_status") or MediaAsset.UPLOAD_UPLOADED,
                            "verification_status": (
                                row.get("verification_status") or MediaAsset.VERIFICATION_PENDING
                            ),
                            "is_active": _bool(row.get("is_active"), True),
                        },
                    )
                elif dataset_type in _LINK_TARGETS:
                    field, column, lookup = _LINK_TARGETS[dataset_type]
                    target = _LINK_MODELS[field].objects.get(**{lookup: row[column].strip()})
                    link = MediaLink.objects.filter(
                        media_type=field,
                        **{field: target},
                        media_asset__asset_code=row["asset_code"].strip(),
                    ).first() or MediaLink(**{field: target})
                    link.media_asset = MediaAsset.objects.get(asset_code=row["asset_code"].strip())
                    link.media_role = (row.get("media_role") or "").strip() or (
                        "logo" if field == "brand" else "gallery"
                    )
                    link.position = _int(row.get("position"), 0) or 0
                    link.is_primary = _bool(row.get("is_primary"), False)
                    link.is_active = _bool(row.get("is_active"), True)
                    link.save()
            processed += 1
        except Exception as exc:
            errors.append(f"Row {idx}: {exc}")

    return processed, errors


def export_media_csv_text(dataset_type: str) -> str:
    if dataset_type not in VALID_MEDIA_CSV_TYPES:
        raise ValidationError(f"Unsupported dataset type: {dataset_type}")

    buf = io.StringIO()
    writer = csv.writer(buf)

    if dataset_type == "media_assets":
        writer.writerow(
            [
                "asset_code",
                "name",
                "provider",
                "cloudinary_asset_id",
                "public_id",
                "secure_url",
                "resource_type",
                "delivery_type",
                "format",
                "width",
                "height",
                "checksum",
                "alt_text",
                "title",
                "copyright_owner",
                "license_type",
                "usage_rights_status",
                "upload_status",
                "verification_status",
                "is_active",
            ]
        )
        for a in MediaAsset.objects.all():
            writer.writerow(
                [
                    a.asset_code,
                    a.name,
                    a.provider,
                    a.cloudinary_asset_id or "",
                    a.public_id,
                    a.secure_url,
                    a.resource_type,
                    a.delivery_type,
                    a.format,
                    a.width or "",
                    a.height or "",
                    a.checksum,
                    a.alt_text,
                    a.title,
                    a.copyright_owner,
                    a.license_type,
                    a.usage_rights_status,
                    a.upload_status,
                    a.verification_status,
                    a.is_active,
                ]
            )
    elif dataset_type in _LINK_TARGETS:
        field, column, lookup = _LINK_TARGETS[dataset_type]
        writer.writerow([column, "asset_code", "media_role", "position", "is_primary", "is_active"])
        for link in MediaLink.objects.filter(media_type=field).select_related(field, "media_asset"):
            writer.writerow(
                [
                    getattr(getattr(link, field), lookup),
                    link.media_asset.asset_code,
                    link.media_role,
                    link.position,
                    link.is_primary,
                    link.is_active,
                ]
            )

    return buf.getvalue()
