from __future__ import annotations

import csv
import io
import json
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from catalog.models import Brand, Category, Product, ProductVariant
from media_master import services
from media_master.models import (
    BrandMedia,
    CategoryMedia,
    MediaAsset,
    MediaAssetTag,
    MediaFolder,
    MediaTag,
    MediaTransformation,
    MediaUploadHistory,
    ProductMedia,
    VariantMedia,
)

VALID_MEDIA_CSV_TYPES = {
    "media_folders",
    "media_transformations",
    "media_tags",
    "media_assets",
    "media_asset_tags",
    "product_media",
    "variant_media",
    "category_media",
    "brand_media",
}


def _bool(val: str | None, default: bool = True) -> bool:
    if val is None or val.strip() == "":
        return default
    return val.strip().lower() in {"1", "true", "yes", "y"}


def _int(val: str | None, default: int | None = None) -> int | None:
    if val is None or val.strip() == "":
        return default
    return int(val.strip())


def import_media_csv_text(
    dataset_type: str, csv_text: str, *, actor: Any = None
) -> tuple[int, list[str]]:
    if dataset_type not in VALID_MEDIA_CSV_TYPES:
        raise ValidationError(f"Unsupported dataset type: {dataset_type}")

    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    processed = 0
    errors: list[str] = []

    for idx, raw in enumerate(reader, start=2):
        row = {k.strip(): (v.strip() if isinstance(v, str) else "") for k, v in raw.items() if k}
        try:
            with transaction.atomic():  # a bad row must not break the ones after it
                if dataset_type == "media_folders":
                    parent = None
                    if row.get("parent_folder_code"):
                        parent = MediaFolder.objects.filter(code=row["parent_folder_code"]).first()
                        if parent is None:
                            raise ValidationError(
                                f"Unknown parent_folder_code '{row['parent_folder_code']}'."
                            )
                    MediaFolder.objects.update_or_create(
                        code=row["code"],
                        defaults={
                            "name": row["name"],
                            "parent_folder": parent,
                            "folder_path": row["folder_path"],
                            "description": row.get("description", ""),
                            "is_active": _bool(row.get("is_active"), True),
                        },
                    )
                elif dataset_type == "media_transformations":
                    params_raw = row.get("transformation_parameters", "{}") or "{}"
                    MediaTransformation.objects.update_or_create(
                        code=row["code"],
                        defaults={
                            "name": row["name"],
                            "description": row.get("description", ""),
                            "resource_type": row.get("resource_type") or MediaAsset.RESOURCE_IMAGE,
                            "width": _int(row.get("width")),
                            "height": _int(row.get("height")),
                            "crop_mode": row.get("crop_mode", "fill"),
                            "gravity": row.get("gravity", "auto"),
                            "quality": row.get("quality", "auto"),
                            "output_format": row.get("output_format", "auto"),
                            "device_pixel_ratio": row.get("device_pixel_ratio", "auto"),
                            "transformation_parameters": json.loads(params_raw),
                            "is_active": _bool(row.get("is_active"), True),
                        },
                    )
                elif dataset_type == "media_tags":
                    MediaTag.objects.update_or_create(
                        code=row["code"],
                        defaults={
                            "name": row["name"],
                            "description": row.get("description", ""),
                            "is_active": _bool(row.get("is_active"), True),
                        },
                    )
                elif dataset_type == "media_assets":
                    folder = None
                    if row.get("folder_code"):
                        folder = MediaFolder.objects.filter(code=row["folder_code"]).first()
                        if folder is None:
                            raise ValidationError(f"Unknown folder_code '{row['folder_code']}'.")
                    secure_url = row.get("secure_url", "")
                    if secure_url:
                        services.validate_remote_url(
                            secure_url,
                            require_allowed_cloudinary_domain=(
                                row.get("provider", MediaAsset.PROVIDER_CLOUDINARY)
                                == MediaAsset.PROVIDER_CLOUDINARY
                            ),
                        )
                    asset, _ = MediaAsset.objects.update_or_create(
                        asset_code=row["asset_code"],
                        defaults={
                            "name": row["name"],
                            "folder": folder,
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
                    MediaUploadHistory.objects.create(
                        media_asset=asset,
                        operation=MediaUploadHistory.OP_CSV_IMPORT,
                        new_public_id=asset.public_id,
                        status=MediaUploadHistory.STATUS_SUCCESS,
                        performed_by=actor if getattr(actor, "is_authenticated", False) else None,
                    )
                elif dataset_type == "media_asset_tags":
                    asset = MediaAsset.objects.get(asset_code=row["asset_code"])
                    tag = MediaTag.objects.get(code=row["tag_code"])
                    MediaAssetTag.objects.get_or_create(media_asset=asset, media_tag=tag)
                elif dataset_type == "product_media":
                    product = Product.objects.get(slug=row["product_slug"])
                    asset = MediaAsset.objects.get(asset_code=row["asset_code"])
                    is_primary = _bool(row.get("is_primary"), False)
                    if is_primary:
                        ProductMedia.objects.filter(product=product, is_primary=True).update(
                            is_primary=False
                        )
                    ProductMedia.objects.update_or_create(
                        product=product,
                        media_asset=asset,
                        media_role=row.get("media_role") or "gallery",
                        defaults={
                            "position": _int(row.get("position"), 0) or 0,
                            "is_primary": is_primary,
                            "is_active": _bool(row.get("is_active"), True),
                        },
                    )
                elif dataset_type == "variant_media":
                    variant = ProductVariant.objects.get(sku=row["variant_sku"])
                    asset = MediaAsset.objects.get(asset_code=row["asset_code"])
                    is_primary = _bool(row.get("is_primary"), False)
                    if is_primary:
                        VariantMedia.objects.filter(variant=variant, is_primary=True).update(
                            is_primary=False
                        )
                    VariantMedia.objects.update_or_create(
                        variant=variant,
                        media_asset=asset,
                        media_role=row.get("media_role") or "gallery",
                        defaults={
                            "position": _int(row.get("position"), 0) or 0,
                            "is_primary": is_primary,
                            "is_active": _bool(row.get("is_active"), True),
                        },
                    )
                elif dataset_type == "category_media":
                    cat = Category.objects.get(slug=row["category_slug"])
                    asset = MediaAsset.objects.get(asset_code=row["asset_code"])
                    role = row.get("media_role") or "primary"
                    is_primary = _bool(row.get("is_primary"), False)
                    if is_primary:
                        CategoryMedia.objects.filter(
                            category=cat, media_role=role, is_primary=True
                        ).update(is_primary=False)
                    CategoryMedia.objects.update_or_create(
                        category=cat,
                        media_asset=asset,
                        media_role=role,
                        defaults={
                            "position": _int(row.get("position"), 0) or 0,
                            "is_primary": is_primary,
                            "is_active": _bool(row.get("is_active"), True),
                        },
                    )
                elif dataset_type == "brand_media":
                    brand = Brand.objects.get(slug=row["brand_slug"])
                    asset = MediaAsset.objects.get(asset_code=row["asset_code"])
                    role = row.get("media_role") or "logo"
                    is_primary = _bool(row.get("is_primary"), False)
                    if is_primary:
                        BrandMedia.objects.filter(
                            brand=brand, media_role=role, is_primary=True
                        ).update(is_primary=False)
                    BrandMedia.objects.update_or_create(
                        brand=brand,
                        media_asset=asset,
                        media_role=role,
                        defaults={
                            "position": _int(row.get("position"), 0) or 0,
                            "is_primary": is_primary,
                            "is_active": _bool(row.get("is_active"), True),
                        },
                    )
            processed += 1
        except Exception as exc:
            errors.append(f"Row {idx}: {exc}")

    return processed, errors


def export_media_csv_text(dataset_type: str) -> str:
    if dataset_type not in VALID_MEDIA_CSV_TYPES:
        raise ValidationError(f"Unsupported dataset type: {dataset_type}")

    buf = io.StringIO()
    writer = csv.writer(buf)

    if dataset_type == "media_folders":
        writer.writerow(
            ["code", "name", "parent_folder_code", "folder_path", "description", "is_active"]
        )
        for f in MediaFolder.objects.select_related("parent_folder").all():
            writer.writerow(
                [
                    f.code,
                    f.name,
                    f.parent_folder.code if f.parent_folder else "",
                    f.folder_path,
                    f.description,
                    f.is_active,
                ]
            )
    elif dataset_type == "media_transformations":
        writer.writerow(
            [
                "code",
                "name",
                "description",
                "resource_type",
                "width",
                "height",
                "crop_mode",
                "gravity",
                "quality",
                "output_format",
                "device_pixel_ratio",
                "transformation_parameters",
                "is_active",
            ]
        )
        for t in MediaTransformation.objects.all():
            writer.writerow(
                [
                    t.code,
                    t.name,
                    t.description,
                    t.resource_type,
                    t.width or "",
                    t.height or "",
                    t.crop_mode,
                    t.gravity,
                    t.quality,
                    t.output_format,
                    t.device_pixel_ratio,
                    json.dumps(t.transformation_parameters),
                    t.is_active,
                ]
            )
    elif dataset_type == "media_tags":
        writer.writerow(["code", "name", "description", "is_active"])
        for tag in MediaTag.objects.all():
            writer.writerow([tag.code, tag.name, tag.description, tag.is_active])
    elif dataset_type == "media_assets":
        writer.writerow(
            [
                "asset_code",
                "name",
                "folder_code",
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
        for a in MediaAsset.objects.select_related("folder").all():
            writer.writerow(
                [
                    a.asset_code,
                    a.name,
                    a.folder.code if a.folder else "",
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
    elif dataset_type == "media_asset_tags":
        writer.writerow(["asset_code", "tag_code"])
        for mat in MediaAssetTag.objects.select_related("media_asset", "media_tag").all():
            writer.writerow([mat.media_asset.asset_code, mat.media_tag.code])
    elif dataset_type == "product_media":
        writer.writerow(
            ["product_slug", "asset_code", "media_role", "position", "is_primary", "is_active"]
        )
        for pm in ProductMedia.objects.select_related("product", "media_asset").all():
            writer.writerow(
                [
                    pm.product.slug,
                    pm.media_asset.asset_code,
                    pm.media_role,
                    pm.position,
                    pm.is_primary,
                    pm.is_active,
                ]
            )
    elif dataset_type == "variant_media":
        writer.writerow(
            ["variant_sku", "asset_code", "media_role", "position", "is_primary", "is_active"]
        )
        for vm in VariantMedia.objects.select_related("variant", "media_asset").all():
            writer.writerow(
                [
                    vm.variant.sku,
                    vm.media_asset.asset_code,
                    vm.media_role,
                    vm.position,
                    vm.is_primary,
                    vm.is_active,
                ]
            )
    elif dataset_type == "category_media":
        writer.writerow(
            ["category_slug", "asset_code", "media_role", "position", "is_primary", "is_active"]
        )
        for cm in CategoryMedia.objects.select_related("category", "media_asset").all():
            writer.writerow(
                [
                    cm.category.slug,
                    cm.media_asset.asset_code,
                    cm.media_role,
                    cm.position,
                    cm.is_primary,
                    cm.is_active,
                ]
            )
    elif dataset_type == "brand_media":
        writer.writerow(
            ["brand_slug", "asset_code", "media_role", "position", "is_primary", "is_active"]
        )
        for bm in BrandMedia.objects.select_related("brand", "media_asset").all():
            writer.writerow(
                [
                    bm.brand.slug,
                    bm.media_asset.asset_code,
                    bm.media_role,
                    bm.position,
                    bm.is_primary,
                    bm.is_active,
                ]
            )

    return buf.getvalue()
