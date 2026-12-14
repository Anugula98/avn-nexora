"""Drop the tables that MediaLink replaced, after checking that nothing would be lost."""

import hashlib
import os

from django.db import migrations

CONFIRM = "DROP_OLD_MEDIA_TABLES"
# Created by 0002, so not worth keeping.
SEEDED_FOLDERS = {
    "avn-nexora", "products", "products-3d-printers", "products-3d-scanners",
    "products-filaments", "products-resins", "products-accessories", "products-spare-parts",
    "products-3d-printed", "products-services", "categories", "categories-icons",
    "categories-banners", "brands", "brands-logos", "marketing", "marketing-homepage",
    "marketing-campaigns", "marketing-social", "videos", "videos-product-demos",
    "videos-printing-process", "videos-360-previews", "website", "website-branding",
    "website-placeholders", "customer-uploads-private",
}
SEEDED_TRANSFORMATIONS = {
    "product-card", "product-thumbnail", "product-detail", "product-zoom", "category-card",
    "category-banner", "homepage-banner", "mobile-banner", "brand-logo", "colour-swatch",
    "video-thumbnail",
}


def find_unsaved_rows(apps):
    """What the tables hold that exists nowhere else."""

    def model(name, app="media_master"):
        return apps.get_model(app, name).objects

    found = []
    assets = model("MediaAsset")
    missing = 0
    for url in model("ProductMedia", "catalog").values_list("image_url", flat=True):
        # 0005 named its copies after the address, so a picture replaced since then still counts.
        code = f"url-{hashlib.sha256(url.encode()).hexdigest()[:24]}"
        if not (assets.filter(secure_url=url) | assets.filter(asset_code=code)).exists():
            missing += 1
    if missing:
        found.append(f"{missing} product picture(s) that are not in the picture library")
    for name, target in (
        ("ProductMedia", "product"),
        ("VariantMedia", "variant"),
        ("CategoryMedia", "category"),
        ("BrandMedia", "brand"),
    ):
        missing = sum(
            not model("MediaLink")
            .filter(media_type=target, media_asset_id=asset_id, **{f"{target}_id": target_id})
            .exists()
            for target_id, asset_id in model(name).values_list(f"{target}_id", "media_asset_id")
        )
        if missing:
            found.append(f"{missing} {target} picture(s) with no MediaLink")
    for label, rows in (
        ("folder(s) added by staff", model("MediaFolder").exclude(code__in=SEEDED_FOLDERS)),
        (
            "image size(s) added by staff",
            model("MediaTransformation").exclude(code__in=SEEDED_TRANSFORMATIONS),
        ),
        ("tag(s)", model("MediaTag").all()),
        ("upload history row(s)", model("MediaUploadHistory").all()),
    ):
        if count := rows.count():
            found.append(f"{count} {label}")
    return found


def stop_if_data_would_be_lost(apps, schema_editor):
    found = find_unsaved_rows(apps)
    if found and os.environ.get(CONFIRM) != "1":
        raise RuntimeError(
            "The old media tables still hold data that is stored nowhere else: "
            + "; ".join(found)
            + ". Nothing was deleted. Check these rows and back up the database, then run "
            f"migrate again with {CONFIRM}=1 to delete them."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("media_master", "0005_copy_pictures_to_links"),
        ("catalog", "0014_product_model_3d_url"),
    ]

    operations = [
        migrations.RunPython(stop_if_data_would_be_lost, migrations.RunPython.noop),
        migrations.RemoveField("mediaasset", "folder"),
        migrations.DeleteModel("MediaAssetTag"),
        migrations.DeleteModel("MediaTag"),
        migrations.DeleteModel("MediaUploadHistory"),
        migrations.DeleteModel("MediaTransformation"),
        migrations.DeleteModel("ProductMedia"),
        migrations.DeleteModel("VariantMedia"),
        migrations.DeleteModel("CategoryMedia"),
        migrations.DeleteModel("BrandMedia"),
        migrations.DeleteModel("MediaFolder"),
    ]
