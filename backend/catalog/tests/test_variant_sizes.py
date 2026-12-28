"""Another size of a product has its own weight, package and picture."""

from __future__ import annotations

import csv
import io
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from catalog.models import Brand, Category, Product, ProductVariant
from catalog.services import export_products_csv, get_variants_by_ids, import_products_csv
from media_master.models import MediaAsset, MediaLink

pytestmark = pytest.mark.django_db

PICTURE = "https://res.cloudinary.com/demo/image/upload/v1/small.jpg"
HEADER = (
    "product_slug,product_name,product_type,brand,category,sku,variant_title,price_inr,gst_rate,"
    "hsn_code,variant_weight_grams,variant_dimensions_cm,variant_image_url\n"
)
ROW = "krishna,Krishna,printed_product,AVN Nexora,Idols,{},{},{},0,3926,{},{},{}\n"


@pytest.fixture
def product() -> Product:
    product = Product.objects.create(
        name="Krishna",
        slug="krishna",
        product_type=Product.TYPE_PRINTED_PRODUCT,
        brand=Brand.objects.create(name="AVN Nexora", slug="avn-nexora"),
        category=Category.objects.create(name="Idols", slug="idols"),
        weight_grams=700,
        dimensions_cm="8 x 6 x 15",
    )
    ProductVariant.objects.create(
        product=product, sku="K-15", title="15 cm / Unpainted", price_inr=Decimal("499"),
        gst_rate=Decimal("0"), hsn_code="3926",
    )
    return product


def _import(*rows: str) -> dict[str, object]:
    return import_products_csv(csv_text=HEADER + "".join(rows), actor=None)


def test_import_gives_a_size_its_own_weight_package_and_picture(product: Product) -> None:
    asset = MediaAsset.objects.create(
        asset_code="small", name="Small", secure_url=PICTURE, is_illustration=True
    )
    small = ROW.format("K-10", "10 cm / Unpainted", 349, 150, "6 x 5 x 10", PICTURE)
    for _ in range(2):  # a second import adds nothing
        assert _import(small) == {"imported": 1, "errors": []}

    variant = ProductVariant.objects.get(sku="K-10")
    assert (variant.weight_grams, variant.dimensions_cm) == (150, "6 x 5 x 10")
    assert MediaLink.objects.get(variant=variant).media_asset == asset
    assert variant.picture_url() == asset.thumbnail
    product.refresh_from_db()
    assert product.weight_grams == 700

    # Blank cells keep what is stored.
    assert _import(ROW.format("K-10", "", "", "", "", ""))["errors"] == []
    variant.refresh_from_db()
    assert (variant.weight_grams, variant.dimensions_cm) == (150, "6 x 5 x 10")


def test_import_replaces_the_picture_of_a_variant(product: Product) -> None:
    row = ROW.format("K-15", "", "", "", "", "{}")
    _import(row.format(PICTURE))
    _import(row.format(PICTURE.replace("small", "new")))
    link = MediaLink.objects.get(variant__sku="K-15")
    assert link.image_url.endswith("new.jpg")


@pytest.mark.parametrize(
    ("weight", "picture"), [("12.5", ""), ("-3", ""), ("", "http://example.com/a.jpg")]
)
def test_import_refuses_bad_cells(product: Product, weight: str, picture: str) -> None:
    result = _import(ROW.format("K-10", "10 cm", 349, weight, "", picture))
    assert result["imported"] == 0
    assert not ProductVariant.objects.filter(sku="K-10").exists()


def test_export_has_the_values_back(product: Product) -> None:
    _import(ROW.format("K-10", "10 cm / Unpainted", 349, 150, "6 x 5 x 10", PICTURE))
    rows = {row["sku"]: row for row in csv.DictReader(io.StringIO(export_products_csv()))}
    assert rows["K-10"]["variant_weight_grams"] == "150"
    assert rows["K-10"]["variant_image_url"] == PICTURE
    assert rows["K-15"]["variant_weight_grams"] == ""


def test_delivery_uses_the_weight_of_the_size(product: Product) -> None:
    _import(ROW.format("K-10", "10 cm / Unpainted", 349, 150, "", ""))
    pks = {v.sku: v.pk for v in product.variants.all()}
    info = get_variants_by_ids(list(pks.values()))
    assert info[pks["K-10"]]["weight_grams"] == 150
    assert info[pks["K-15"]]["weight_grams"] == 700

    data = APIClient().get("/api/v1/catalog/products/krishna/").json()
    weights = {v["sku"]: v["weight_grams"] for v in data["variants"]}
    assert weights == {"K-10": 150, "K-15": None}


def test_import_marks_a_render_and_a_photo(product: Product) -> None:
    header = HEADER.replace("variant_image_url", "variant_image_url,variant_image_is_illustration")
    for cell, expected in (("true", True), ("", True), ("false", False)):
        row = ROW.format("K-15", "", "", "", "", f"{PICTURE},{cell}")
        assert import_products_csv(csv_text=header + row, actor=None)["errors"] == []
        assert MediaLink.objects.get(variant__sku="K-15").is_illustration is expected
    bad = ROW.format("K-15", "", "", "", "", f"{PICTURE},maybe")
    assert import_products_csv(csv_text=header + bad, actor=None)["imported"] == 0
