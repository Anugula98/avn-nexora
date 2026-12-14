from __future__ import annotations

from typing import Any

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from catalog.models import Brand, Category, Product
from media_master.library import MIRRORED_FIELDS, follow_picture_field, mirror_main_picture
from media_master.models import MediaAsset, MediaLink

_TYPES: dict[type, str] = {
    Product: MediaLink.TYPE_PRODUCT,
    Category: MediaLink.TYPE_CATEGORY,
    Brand: MediaLink.TYPE_BRAND,
}


@receiver([post_save, post_delete], sender=MediaLink)
def link_changed(instance: MediaLink, raw: bool = False, **kwargs: Any) -> None:
    if not raw:
        mirror_main_picture(instance)


@receiver(post_save, sender=MediaAsset)
def asset_changed(instance: MediaAsset, created: bool, raw: bool = False, **kwargs: Any) -> None:
    if not raw and not created:
        for link in instance.links.all():
            mirror_main_picture(link)


@receiver(post_save, sender=Product)
@receiver(post_save, sender=Category)
@receiver(post_save, sender=Brand)
def picture_field_changed(
    sender: type,
    instance: Any,
    raw: bool = False,
    update_fields: frozenset[str] | None = None,
    **kwargs: Any,
) -> None:
    media_type = _TYPES[sender]
    if raw or (update_fields is not None and MIRRORED_FIELDS[media_type][0] not in update_fields):
        return
    follow_picture_field(media_type, instance)
