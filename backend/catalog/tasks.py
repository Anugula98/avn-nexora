from __future__ import annotations

import io
import logging
from pathlib import Path

from celery import shared_task
from django.conf import settings
from PIL import Image

from media_master.models import MediaAsset

logger = logging.getLogger(__name__)


@shared_task
def send_stock_alerts_task() -> int:
    """Email the visitors who asked about a variant that is in stock again."""
    from catalog.stock_alerts import send_due_alerts  # it imports modules that import this one

    return send_due_alerts()


@shared_task
def generate_responsive_media(asset_id: int) -> dict[str, str]:
    """Generate 300px thumb and 800px medium variants for pictures stored on this server."""
    media = MediaAsset.objects.filter(pk=asset_id).first()
    if media is None:
        return {"status": "not_found"}

    if not media.secure_url.startswith(settings.MEDIA_URL):
        return {"status": "skipped_remote"}

    rel_path = media.secure_url[len(settings.MEDIA_URL) :].lstrip("/")
    src_path = Path(settings.MEDIA_ROOT) / rel_path
    if not src_path.exists():
        logger.warning("Source media file missing for asset_id=%s", asset_id)
        return {"status": "missing_file"}

    with Image.open(src_path) as img:
        rgb_img = img.convert("RGB")
        for label, max_dim in (("thumb", 300), ("medium", 800)):
            copy_img = rgb_img.copy()
            copy_img.thumbnail((max_dim, max_dim))
            out_name = f"{src_path.stem}_{label}.webp"
            out_path = src_path.parent / out_name
            buf = io.BytesIO()
            copy_img.save(buf, format="WEBP", quality=85)
            out_path.write_bytes(buf.getvalue())
            out_rel = out_path.relative_to(settings.MEDIA_ROOT).as_posix()
            setattr(media, f"{label}_url", f"{settings.MEDIA_URL}{out_rel}")

    media.save(update_fields=["thumb_url", "medium_url"])
    return {"status": "ok", "thumb_url": media.thumb_url, "medium_url": media.medium_url}
