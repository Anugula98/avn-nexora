"""Put pictures in the library and keep the catalogue's own picture fields in step."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile

from common.media_service import MediaService, MediaServiceError
from media_master.models import MediaAsset, MediaLink

MAX_IMAGE_BYTES = 10 * 1024 * 1024
# The catalogue fields that hold a copy of the main picture: (address field, thumbnail field).
MIRRORED_FIELDS = {
    MediaLink.TYPE_PRODUCT: ("image_url", "thumbnail_url"),
    MediaLink.TYPE_CATEGORY: ("image_url", None),
    MediaLink.TYPE_BRAND: ("logo_url", None),
}


def public_id_from_url(url: str) -> str:
    match = re.search(r"/image/upload/(?:.*/)?v[0-9]+/(.+?)(?:\.[a-zA-Z0-9]+)?$", url)
    return match.group(1) if match else ""


def asset_for_url(
    url: str, *, name: str, thumb_url: str = "", medium_url: str = ""
) -> MediaAsset:
    """The library entry for an address, added if it is new."""
    asset = MediaAsset.objects.filter(secure_url=url).order_by("-is_active", "id").first()
    if asset is not None:
        if not asset.is_active:
            asset.is_active = True
            asset.save(update_fields=["is_active", "updated_at"])
        return asset
    digest = hashlib.sha256(url.encode()).hexdigest()[:24]
    asset, _ = MediaAsset.objects.get_or_create(
        asset_code=f"url-{digest}",
        defaults={
            "name": name[:255],
            "provider": (
                MediaAsset.PROVIDER_CLOUDINARY
                if public_id_from_url(url)
                else MediaAsset.PROVIDER_EXTERNAL
            ),
            "public_id": public_id_from_url(url),
            "secure_url": url,
            "thumb_url": thumb_url,
            "medium_url": medium_url,
            "upload_status": MediaAsset.UPLOAD_UPLOADED,
        },
    )
    return asset


def upload_picture(file_obj: UploadedFile, *, folder: str) -> dict[str, Any]:
    """Upload to Cloudinary and return the values for a ``MediaAsset``.

    Every upload gets a new address, so browsers and the CDN never show an older picture.
    """
    if (file_obj.size or 0) > MAX_IMAGE_BYTES:
        raise ValidationError("The picture must not be larger than 10 MB.")
    if not MediaService.is_configured():
        raise ValidationError("Cloudinary is not configured, so pictures cannot be uploaded.")
    try:
        uploaded = MediaService.upload_image(file_obj, folder=f"avn-nexora/{folder}")
    except MediaServiceError as exc:
        raise ValidationError(f"The upload failed: {exc}") from exc
    return {
        "provider": MediaAsset.PROVIDER_CLOUDINARY,
        "public_id": uploaded.public_id,
        "secure_url": uploaded.secure_url,
        "thumb_url": "",
        "medium_url": "",
        "width": uploaded.width or None,
        "height": uploaded.height or None,
        "format": uploaded.format,
        "file_size_bytes": file_obj.size,
        "original_filename": (file_obj.name or "")[:255],
        "upload_status": MediaAsset.UPLOAD_UPLOADED,
    }


def main_link(**target: Any) -> MediaLink | None:
    return MediaLink.objects.live().select_related("media_asset").filter(**target).first()


def mirror_main_picture(link: MediaLink) -> None:
    """Copy the main picture's address to the product, category or brand."""
    fields = MIRRORED_FIELDS.get(link.media_type)
    if fields is None:
        return
    url_field, thumb_field = fields
    target_id = getattr(link, f"{link.media_type}_id")
    main = main_link(**{"media_type": link.media_type, f"{link.media_type}_id": target_id})
    values = {url_field: main.image_url if main else ""}
    if thumb_field:
        values[thumb_field] = main.thumb_url if main else ""
    model = MediaLink._meta.get_field(link.media_type).related_model
    model._default_manager.filter(pk=target_id).update(**values)  # type: ignore[union-attr]


def follow_picture_field(media_type: str, instance: Any) -> None:
    """Take over an address written straight to a catalogue field (CSV import, admin or API)."""
    url_field, thumb_field = MIRRORED_FIELDS[media_type]
    url = getattr(instance, url_field)
    link = main_link(media_type=media_type, **{media_type: instance})
    if link is not None and link.image_url == url:
        return
    if not url:
        if link is not None and media_type != MediaLink.TYPE_PRODUCT:
            link.is_active = False
            link.save(update_fields=["is_active", "is_primary", "updated_at"])
        elif link is not None:
            mirror_main_picture(link)  # a product's main picture comes from its gallery
        return
    thumb_url = getattr(instance, thumb_field) if thumb_field else ""
    if link is not None and thumb_url == link.thumb_url:
        thumb_url = ""  # still the old picture's thumbnail
    asset = asset_for_url(url, name=instance.name, thumb_url=thumb_url)
    if link is not None:
        link.media_asset = asset
        link.save(update_fields=["media_asset", "media_type", "updated_at"])
        return
    MediaLink.objects.create(
        **{media_type: instance},
        media_asset=asset,
        media_role="logo" if media_type == MediaLink.TYPE_BRAND else "primary",
        alt_text=instance.name[:255],
        is_primary=True,
    )
