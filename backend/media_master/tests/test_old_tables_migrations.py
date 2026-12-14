"""Moving to MediaLink: the pictures are copied, and nothing unsaved is ever dropped."""

from __future__ import annotations

from importlib import import_module
from typing import Any

import pytest
from django.db import connection
from django.db.migrations.loader import MigrationLoader

from catalog.models import Brand, Category, Product, ProductVariant
from media_master.models import MediaAsset, MediaLink

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(
        connection.vendor != "postgresql", reason="SQLite cannot change tables in a transaction"
    ),
]
CDN = "https://res.cloudinary.com/demo/image/upload"
copy = import_module("media_master.migrations.0005_copy_pictures_to_links")
remove = import_module("media_master.migrations.0006_remove_old_media_tables")


@pytest.fixture
def old_apps() -> Any:
    """The old tables, rebuilt empty for one test. The test's rollback removes them again."""
    apps = (
        MigrationLoader(connection)
        .project_state(
            [
                ("media_master", copy.__name__.rsplit(".", 1)[1]),
                ("catalog", "0014_product_model_3d_url"),
            ]
        )
        .apps
    )
    asset = apps.get_model("media_master", "MediaAsset")
    with connection.schema_editor() as editor:
        editor.create_model(apps.get_model("media_master", "MediaFolder"))
        editor.add_field(asset, asset._meta.get_field("folder"))
        for name in (
            "ProductMedia",
            "VariantMedia",
            "CategoryMedia",
            "BrandMedia",
            "MediaTransformation",
            "MediaTag",
            "MediaUploadHistory",
        ):
            editor.create_model(apps.get_model("media_master", name))
        editor.create_model(apps.get_model("catalog", "ProductMedia"))
    return apps


@pytest.fixture
def product(old_apps: Any) -> Product:
    return Product.objects.create(
        name="DEMO Spool",
        slug="demo-spool",
        product_type="filament",
        brand=Brand.objects.create(name="DEMO Brand", slug="demo-brand"),
        category=Category.objects.create(name="DEMO Filaments", slug="filaments"),
    )


def add_old_picture(apps: Any, product: Product, name: str, **values: Any) -> None:
    apps.get_model("catalog", "ProductMedia").objects.create(
        product_id=product.pk, image_url=f"{CDN}/v1/{name}.png", alt_text=name, **values
    )


def test_copies_older_pictures_once_and_keeps_the_old_rows(old_apps: Any, product: Product) -> None:
    variant = ProductVariant.objects.create(
        product=product, sku="DEMO-2", title="Blue", price_inr="1.00"
    )
    add_old_picture(old_apps, product, "old-a", is_primary=True)
    add_old_picture(old_apps, product, "old-b", is_primary=True)
    add_old_picture(old_apps, product, "blue", variant_id=variant.pk)
    Product.objects.filter(pk=product.pk).update(image_url=f"{CDN}/v1/unused.png")
    Brand.objects.filter(pk=product.brand_id).update(logo_url=f"{CDN}/v1/logo.png")
    accessories = Category.objects.create(name="Accessories", slug="accessories")
    old_apps.get_model("media_master", "CategoryMedia").objects.create(
        category_id=accessories.pk,
        media_asset=old_apps.get_model("media_master", "MediaAsset").objects.create(
            asset_code="own", name="own", secure_url=f"{CDN}/v1/own.png"
        ),
        is_primary=True,
    )

    for _ in range(2):
        copy.copy_pictures(old_apps, None)

    links = MediaLink.objects.filter(product=product).order_by("id")
    assert [(link.alt_text, link.media_type, link.is_primary) for link in links] == [
        ("old-a", "product", True),
        ("old-b", "product", False),
        ("blue", "variant", False),
    ]
    for row in (product, accessories, product.category):
        row.refresh_from_db()
    assert product.image_url.endswith("/old-a.png")
    assert MediaAsset.objects.filter(secure_url__endswith="/unused.png").exists()
    assert accessories.image_url.endswith("/own.png")  # the website's default never replaces it
    assert "/avn-nexora/categories/filaments.png" in product.category.image_url
    assert MediaLink.objects.filter(brand=product.brand).count() == 1
    assert MediaLink.objects.filter(site_slot="share_image").count() == 1
    assert old_apps.get_model("catalog", "ProductMedia").objects.count() == 3

    # Everything is copied, so the old tables may go, even after a picture was replaced.
    MediaAsset.objects.filter(secure_url__endswith="/old-b.png").update(secure_url=f"{CDN}/n.png")
    remove.stop_if_data_would_be_lost(old_apps, None)


def test_stops_while_a_picture_is_not_copied(
    old_apps: Any, product: Product, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_old_picture(old_apps, product, "late")
    asset = old_apps.get_model("media_master", "MediaAsset").objects.create(
        asset_code="late", name="late"
    )
    old_apps.get_model("media_master", "BrandMedia").objects.create(
        brand_id=product.brand_id, media_asset=asset
    )
    with pytest.raises(RuntimeError, match="1 product picture.*1 brand picture.*Nothing was"):
        remove.stop_if_data_would_be_lost(old_apps, None)
    monkeypatch.setenv("DROP_OLD_MEDIA_TABLES", "1")
    remove.stop_if_data_would_be_lost(old_apps, None)


def test_only_the_default_folders_and_sizes_may_go_unasked(old_apps: Any) -> None:
    seed = import_module("media_master.migrations.0002_seed_folders_and_transformations")
    seed.seed_media_defaults(old_apps, None)
    assert remove.find_unsaved_rows(old_apps) == []
    old_apps.get_model("media_master", "MediaFolder").objects.create(
        code="ours", name="Ours", folder_path="ours/"
    )
    old_apps.get_model("media_master", "MediaTag").objects.create(code="sale", name="Sale")
    assert remove.find_unsaved_rows(old_apps) == ["1 folder(s) added by staff", "1 tag(s)"]
