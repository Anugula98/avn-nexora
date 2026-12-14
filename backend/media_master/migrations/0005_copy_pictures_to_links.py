"""Fill MediaLink from the older tables and fields, and from addresses the website had in its code.

Nothing is deleted: the older tables keep their rows until a later release drops them.
"""

import hashlib
import re

from django.db import migrations

CLOUD = "https://res.cloudinary.com/venkat1998/image/upload"
SITE_CATEGORY_PICTURES = {
    "3d-printers": "v1797230155/avn-nexora/categories/3d-printers.png",
    "3d-scanners": "v1797230155/avn-nexora/categories/3d-scanners.png",
    "filaments": "v1797230155/avn-nexora/categories/filaments.png",
    "resins": "v1797230155/avn-nexora/categories/resins.png",
    "resin": "v1797230155/avn-nexora/categories/resins.png",
    "accessories": "v1797230155/avn-nexora/categories/accessories.png",
    "spare-parts": "v1797230156/avn-nexora/categories/spare-parts.png",
    "3d-printing-services": "v1797230155/avn-nexora/categories/3d-printing-services.png",
}
SHARE_IMAGE = "v1797231732/avn-nexora/CMS/og-share.png"
SHARE_ALT = "AVN Nexora: 3D printing and custom manufacturing"


def copy_pictures(apps, schema_editor):
    MediaAsset = apps.get_model("media_master", "MediaAsset")
    MediaLink = apps.get_model("media_master", "MediaLink")
    Product = apps.get_model("catalog", "Product")
    Category = apps.get_model("catalog", "Category")
    Brand = apps.get_model("catalog", "Brand")

    def asset_for(url, name, thumb="", medium=""):
        asset = MediaAsset.objects.filter(secure_url=url).order_by("id").first()
        if asset is None:
            match = re.search(r"/image/upload/(?:.*/)?v[0-9]+/(.+?)(?:\.[a-zA-Z0-9]+)?$", url)
            asset = MediaAsset.objects.create(
                asset_code=f"url-{hashlib.sha256(url.encode()).hexdigest()[:24]}",
                name=name[:255],
                provider="cloudinary" if match else "external",
                public_id=match.group(1)[:320] if match else "",
                secure_url=url,
                thumb_url=thumb,
                medium_url=medium,
                upload_status="uploaded",
            )
        return asset

    def link(media_type, asset, *, primary, **values):
        target = {"media_type": media_type}
        key = "site_slot" if media_type == "site" else media_type
        target[key] = values[key]
        if MediaLink.objects.filter(media_asset=asset, **target).exists():
            return
        MediaLink.objects.create(
            media_type=media_type,
            media_asset=asset,
            is_primary=primary
            and not MediaLink.objects.filter(is_primary=True, **target).exists(),
            **values,
        )

    for row in apps.get_model("catalog", "ProductMedia").objects.select_related("product"):
        asset = asset_for(row.image_url, row.alt_text or row.product.name, row.thumb_url, row.medium_url)
        link(
            "variant" if row.variant_id else "product",
            asset,
            primary=row.is_primary,
            product=row.product,
            alt_text=row.alt_text,
            position=row.sort_order,
            **({"variant": row.variant} if row.variant_id else {}),
        )

    for model, media_type in (
        ("ProductMedia", "product"),
        ("VariantMedia", "variant"),
        ("CategoryMedia", "category"),
        ("BrandMedia", "brand"),
    ):
        rows = apps.get_model("media_master", model).objects.select_related("media_asset", media_type)
        for row in rows:
            target = getattr(row, media_type)
            extra = {"product": target.product} if media_type == "variant" else {}
            link(
                media_type,
                row.media_asset,
                primary=row.is_primary and row.is_active,
                media_role=row.media_role,
                position=row.position,
                is_active=row.is_active,
                **{media_type: target},
                **extra,
            )

    for product in Product.objects.exclude(image_url=""):
        # The website shows the gallery first, so image_url only fills an empty gallery.
        asset = asset_for(product.image_url, product.name, product.thumbnail_url)
        if not MediaLink.objects.filter(product=product, media_type="product").exists():
            link("product", asset, primary=True, product=product, alt_text=product.name[:255])
    for category in Category.objects.all():
        url = category.image_url
        if not url and not MediaLink.objects.filter(category=category).exists():
            path = SITE_CATEGORY_PICTURES.get(category.slug)
            url = f"{CLOUD}/{path}" if path else ""
        if url:
            link(
                "category",
                asset_for(url, category.name),
                primary=True,
                media_role="primary",
                category=category,
                alt_text=category.name,
            )
    for brand in Brand.objects.exclude(logo_url=""):
        asset = asset_for(brand.logo_url, brand.name)
        link("brand", asset, primary=True, media_role="logo", brand=brand, alt_text=brand.name)
    link(
        "site",
        asset_for(f"{CLOUD}/{SHARE_IMAGE}", "Link preview"),
        primary=True,
        site_slot="share_image",
        media_role="banner",
        alt_text=SHARE_ALT,
    )

    # The catalogue's own fields are copies of the main picture from now on.
    def main(**target):
        return (
            MediaLink.objects.filter(is_active=True, media_asset__is_active=True, **target)
            .select_related("media_asset")
            .order_by("-is_primary", "position", "id")
            .first()
        )

    for model, media_type, field in (
        (Product, "product", "image_url"),
        (Category, "category", "image_url"),
        (Brand, "brand", "logo_url"),
    ):
        for row in model.objects.all():
            picture = main(media_type=media_type, **{media_type: row})
            url = picture.media_asset.secure_url if picture else ""
            if not url or url == getattr(row, field) or len(url) > 500:
                continue
            values = {field: url}
            if media_type == "product":
                values["thumbnail_url"] = picture.media_asset.thumb_url
            model.objects.filter(pk=row.pk).update(**values)


class Migration(migrations.Migration):
    dependencies = [("media_master", "0004_media_link"), ("catalog", "0014_product_model_3d_url")]

    operations = [migrations.RunPython(copy_pictures, migrations.RunPython.noop)]
