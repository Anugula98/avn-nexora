from __future__ import annotations

import io
from importlib import import_module
from typing import Any

import pytest
from django.contrib.admin.sites import site
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.db.migrations.loader import MigrationLoader
from django.test import Client
from django.urls import reverse
from PIL import Image

from accounts.models import User
from catalog.models import Brand, Category, Product, ProductVariant
from catalog.models import ProductMedia as OldProductMedia
from catalog.serializers import ProductListSerializer
from common.media_service import ImageUrl, MediaService
from media_master.library import asset_for_url
from media_master.models import CategoryMedia, MediaAsset, MediaLink

pytestmark = pytest.mark.django_db
CDN = "https://res.cloudinary.com/demo/image/upload"


@pytest.fixture
def product() -> Product:
    return Product.objects.create(
        name="DEMO Spool",
        slug="demo-spool",
        product_type="filament",
        brand=Brand.objects.create(name="DEMO Brand", slug="demo-brand"),
        category=Category.objects.create(name="DEMO Filaments", slug="filaments"),
    )


def picture(name: str) -> MediaAsset:
    return asset_for_url(f"{CDN}/v1/{name}.png", name=name)


def url_of(item: Any, field: str = "image_url") -> str:
    item.refresh_from_db()
    return str(getattr(item, field))


def test_the_main_picture_is_mirrored_and_only_one_stays_main(product: Product) -> None:
    first = MediaLink.objects.create(product=product, media_asset=picture("a"), is_primary=True)
    second = MediaLink.objects.create(product=product, media_asset=picture("b"), is_primary=True)
    first.refresh_from_db()
    assert (first.is_primary, second.media_type) == (False, "product")
    assert url_of(product).endswith("/b.png")
    assert "w_300" in product.thumbnail_url

    second.is_active = False
    second.save()
    assert url_of(product).endswith("/a.png")
    first.delete()
    second.delete()
    assert url_of(product) == ""


def test_replacing_a_library_picture_changes_every_place(product: Product) -> None:
    asset = picture("shared")
    MediaLink.objects.create(category=product.category, media_asset=asset, is_primary=True)
    MediaLink.objects.create(brand=product.brand, media_asset=asset, is_primary=True)
    asset.secure_url = f"{CDN}/v2/shared.png"
    asset.save()
    assert url_of(product.category) == url_of(product.brand, "logo_url") == f"{CDN}/v2/shared.png"


def test_a_picture_address_from_csv_or_the_api_becomes_the_main_picture(product: Product) -> None:
    category = product.category
    for version in ("v1", "v2"):
        category.image_url = f"{CDN}/{version}/tile.png"
        category.save()
    link = MediaLink.objects.get(category=category)
    assert link.image_url == url_of(category) == f"{CDN}/v2/tile.png"
    category.image_url = ""
    category.save()
    assert not MediaLink.objects.live().filter(category=category).exists()


def test_gallery_shape_order_and_query_count(
    product: Product, django_assert_num_queries: Any
) -> None:
    variant = ProductVariant.objects.create(
        product=product, sku="DEMO-1", title="Red", price_inr="1.00"
    )
    MediaLink.objects.create(variant=variant, media_asset=picture("red"), is_primary=True)
    MediaLink.objects.create(product=product, media_asset=picture("two"), position=2)
    MediaLink.objects.create(product=product, media_asset=picture("main"), is_primary=True)
    MediaLink.objects.create(product=product, media_asset=picture("off"), is_active=False)
    products = Product.objects.prefetch_related("media_links__media_asset")
    with django_assert_num_queries(3):
        gallery = products.get(pk=product.pk).gallery()
    assert [link.media_asset.name for link in gallery] == ["main", "two", "red"]

    media = ProductListSerializer(products.get(pk=product.pk)).data["media"]
    assert [(row["variant_id"], row["is_primary"]) for row in media] == [
        (None, True),
        (None, False),
        (variant.pk, False),
    ]
    assert set(media[0]) == {
        "id",
        "variant_id",
        "image_url",
        "thumb_url",
        "medium_url",
        "alt_text",
        "is_primary",
    }
    assert "c_limit,w_800" in media[0]["medium_url"]


def test_database_refuses_a_link_with_two_places(product: Product) -> None:
    link = MediaLink.objects.create(product=product, media_asset=picture("a"))
    with pytest.raises(IntegrityError), transaction.atomic():
        MediaLink.objects.filter(pk=link.pk).update(brand=product.brand)


def test_migration_copies_older_pictures_once_and_keeps_the_old_rows(product: Product) -> None:
    variant = ProductVariant.objects.create(
        product=product, sku="DEMO-2", title="Blue", price_inr="1.00"
    )
    for name, main, target in (
        ("old-a", True, None),
        ("old-b", True, None),
        ("blue", False, variant),
    ):
        OldProductMedia.objects.create(
            product=product,
            variant=target,
            image_url=f"{CDN}/v1/{name}.png",
            thumb_url=f"{CDN}/w_300/v1/{name}.png",
            alt_text=name,
            is_primary=main,
        )
    Product.objects.filter(pk=product.pk).update(image_url=f"{CDN}/v1/unused.png")
    Brand.objects.filter(pk=product.brand_id).update(logo_url=f"{CDN}/v1/logo.png")
    accessories = Category.objects.create(name="Accessories", slug="accessories")
    CategoryMedia.objects.create(category=accessories, media_asset=picture("own"), is_primary=True)

    migration = import_module("media_master.migrations.0005_copy_pictures_to_links")
    # The models as they are while migrating: no signals and no custom save().
    state = MigrationLoader(connection).project_state([("media_master", "0004_media_link")])
    for _ in range(2):
        migration.copy_pictures(state.apps, None)

    links = MediaLink.objects.filter(product=product)
    assert [(link.alt_text, link.media_type, link.is_primary) for link in links.order_by("id")] == [
        ("old-a", "product", True),
        ("old-b", "product", False),
        ("blue", "variant", False),
    ]
    assert url_of(product).endswith("/old-a.png")
    assert MediaAsset.objects.filter(secure_url__endswith="/unused.png").exists()
    assert url_of(accessories).endswith("/own.png")  # the website's default never replaces it
    assert "/avn-nexora/categories/filaments.png" in url_of(product.category)
    assert MediaLink.objects.filter(brand=product.brand).count() == 1
    assert MediaLink.objects.filter(site_slot="share_image").count() == 1
    assert OldProductMedia.objects.count() == 3


@pytest.fixture
def staff(client: Client) -> Client:
    client.force_login(
        User.objects.create_superuser(email="media@demo.invalid", password="StrongPassword!2026")
    )
    return client


@pytest.fixture
def uploads(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    folders: list[str] = []

    def upload(file_obj: Any, folder: str = "", **kwargs: Any) -> ImageUrl:
        folders.append(folder)
        public_id = f"{folder}/{len(folders)}"
        return ImageUrl(f"{CDN}/v9/{public_id}.png", public_id, 1, 1, "png")

    monkeypatch.setattr(MediaService, "is_configured", staticmethod(lambda: True))
    monkeypatch.setattr(MediaService, "upload_image", staticmethod(upload))
    return folders


def png() -> SimpleUploadedFile:
    data = io.BytesIO()
    Image.new("RGB", (2, 2)).save(data, "PNG")
    return SimpleUploadedFile("demo.png", data.getvalue(), content_type="image/png")


def test_staff_set_a_category_picture_by_upload(
    staff: Client, uploads: list[str], product: Product
) -> None:
    category = product.category
    page = reverse("admin:catalog_category_change", args=[category.pk])
    assert staff.get(page).status_code == 200
    data = {
        "name": category.name,
        "slug": category.slug,
        "position": 0,
        "is_active": "on",
        "media_links-TOTAL_FORMS": 1,
        "media_links-INITIAL_FORMS": 0,
        "media_links-0-upload_image": png(),
        "media_links-0-position": 0,
        "media_links-0-is_primary": "on",
        "media_links-0-is_active": "on",
    }
    response = staff.post(page, data)
    assert response.status_code == 302, response.context["errors"]
    assert uploads == ["avn-nexora/categories"]
    assert url_of(category) == f"{CDN}/v9/avn-nexora/categories/1.png"


def test_staff_replace_the_link_preview_and_must_choose_one_place(
    staff: Client, uploads: list[str], product: Product
) -> None:
    page = reverse("admin:media_master_medialink_add")
    base = {"position": 0, "is_primary": "on", "is_active": "on"}
    nowhere = staff.post(page, {**base, "upload_image": png()})
    both = staff.post(
        page,
        {**base, "upload_image": png(), "site_slot": "share_image", "brand": product.brand_id},
    )
    assert b"Choose one place" in nowhere.content
    assert b"Choose one place" in both.content
    assert uploads == []
    assert (
        staff.post(page, {**base, "upload_image": png(), "site_slot": "share_image"}).status_code
        == 302
    )
    main = MediaLink.objects.filter(site_slot="share_image").first()
    assert main is not None
    assert main.image_url == f"{CDN}/v9/avn-nexora/library/1.png"


def test_staff_replace_a_library_picture(
    staff: Client, uploads: list[str], product: Product
) -> None:
    asset = picture("tile")
    MediaLink.objects.create(category=product.category, media_asset=asset, is_primary=True)
    page = reverse("admin:media_master_mediaasset_change", args=[asset.pk])
    data = {"name": "Tile", "secure_url": asset.secure_url, "asset_code": asset.asset_code}
    assert staff.post(page, {**data, "is_active": "on", "upload_image": png()}).status_code == 302
    assert url_of(product.category) == f"{CDN}/v9/avn-nexora/library/1.png"


def test_bulk_deactivate_updates_the_catalogue(staff: Client, product: Product) -> None:
    link = MediaLink.objects.create(
        category=product.category, media_asset=picture("a"), is_primary=True
    )
    page = reverse("admin:media_master_medialink_changelist")
    for action, shown in (("deactivate_selected", False), ("activate_selected", True)):
        staff.post(page, {"action": action, "_selected_action": [link.pk]})
        assert bool(url_of(product.category)) is shown


def test_picture_screens_open_and_the_old_ones_are_gone(staff: Client, product: Product) -> None:
    MediaLink.objects.create(product=product, media_asset=picture("a"), is_primary=True)
    for name in ("media_master_mediaasset", "media_master_medialink", "catalog_product"):
        assert staff.get(reverse(f"admin:{name}_changelist")).status_code == 200
        assert staff.get(reverse(f"admin:{name}_add")).status_code == 200
    product_page = reverse("admin:catalog_product_change", args=[product.pk])
    assert staff.get(product_page).status_code == 200
    assert not site.is_registered(OldProductMedia)
    assert not site.is_registered(CategoryMedia)


def test_duplicating_a_product_keeps_its_gallery(product: Product) -> None:
    variant = ProductVariant.objects.create(
        product=product, sku="DEMO-3", title="Green", price_inr="1.00"
    )
    MediaLink.objects.create(product=product, media_asset=picture("a"), is_primary=True)
    MediaLink.objects.create(variant=variant, media_asset=picture("green"))
    product.refresh_from_db()
    copy = site._registry[Product]._clone_product(product)  # type: ignore[attr-defined]
    assert [link.media_asset.name for link in copy.gallery()] == ["a", "green"]
    assert copy.gallery()[1].variant.product_id == copy.pk
    assert url_of(copy) == product.image_url
