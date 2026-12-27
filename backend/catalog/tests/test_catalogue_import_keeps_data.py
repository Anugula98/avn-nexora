"""Importing a file must never wipe what was set in the admin, or guess a tax code."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from django.contrib import admin
from rest_framework.test import APIClient

from catalog.models import (
    Brand,
    Category,
    Product,
    ProductCompatibility,
    ProductVariant,
)
from catalog.services import export_products_csv, import_products_csv

pytestmark = pytest.mark.django_db

PICTURE = "https://res.cloudinary.com/demo/image/upload/sample.jpg"


def _import(model: Any, text: str) -> tuple[int, list[str]]:
    return admin.site._registry[model].import_csv_text(text, None)  # type: ignore[attr-defined]


@pytest.fixture
def variant() -> ProductVariant:
    product = Product.objects.create(
        name="PLA+ Filament",
        slug="pla-plus",
        product_type=Product.TYPE_FILAMENT,
        brand=Brand.objects.create(name="AVN Nexora", slug="avn-nexora"),
        category=Category.objects.create(name="PLA", slug="pla"),
        short_description="Kept",
    )
    return ProductVariant.objects.create(
        product=product, sku="PLA-1", title="Black / 1 kg", price_inr=Decimal("599"),
        mrp_inr=Decimal("1299"), hsn_code="3916", colour="Black", colour_hex="#101010",
        material="PLA+", is_active=False,
    )


def test_blank_cells_keep_category_and_brand_pictures_and_texts() -> None:
    Category.objects.create(
        name="Resins", slug="resins", image_url=PICTURE, description="Text", is_active=False
    )
    Brand.objects.create(name="E3D", slug="e3d", logo_url=PICTURE, description="Text")

    assert _import(Category, "slug,name,image_url,description\nresins,Resins,,\n") == (1, [])
    assert _import(Brand, "slug,name,logo_url,description\ne3d,E3D,,\n") == (1, [])

    category = Category.objects.get(slug="resins")
    assert (category.image_url, category.description, category.is_active) == (
        PICTURE, "Text", False
    )
    brand = Brand.objects.get(slug="e3d")
    assert (brand.logo_url, brand.description) == (PICTURE, "Text")


def test_a_new_category_marked_inactive_stays_hidden() -> None:
    text = "slug,name,is_active\ntoys,Toys,false\ngifts,Gifts,true\n"
    assert _import(Category, text) == (2, [])
    assert not Category.objects.get(slug="toys").is_active
    assert Category.objects.get(slug="gifts").is_active


def test_unknown_parent_category_is_reported() -> None:
    count, errors = _import(Category, "slug,name,parent_slug\nnozzles,Nozzles,missing\n")
    assert count == 0
    assert "missing" in errors[0]
    assert not Category.objects.filter(slug="nozzles").exists()


def test_product_import_fills_texts_and_keeps_the_rest(variant: ProductVariant) -> None:
    result = import_products_csv(
        csv_text=(
            "product_slug,product_name,product_type,brand,category,sku,variant_title,price_inr,"
            "hsn_code,short_description,description,colour_hex\n"
            "pla-plus,PLA+ Filament,filament,AVN Nexora,pla,PLA-1,,,,,Long text,\n"
        ),
        actor=None,
    )
    assert result == {"imported": 1, "errors": []}
    variant.refresh_from_db()
    assert (variant.title, variant.price_inr, variant.mrp_inr) == (
        "Black / 1 kg", Decimal("599"), Decimal("1299")
    )
    assert (variant.hsn_code, variant.colour_hex, variant.material) == ("3916", "#101010", "PLA+")
    assert variant.is_active is False
    product = Product.objects.get(slug="pla-plus")
    assert (product.short_description, product.description) == ("Kept", "Long text")


@pytest.mark.parametrize(
    ("hsn", "colour_hex", "message"),
    [("", "", "hsn_code is required"), ("3916", "black", "colour_hex must look like")],
)
def test_product_import_refuses_a_guessed_tax_code_or_a_bad_swatch(
    hsn: str, colour_hex: str, message: str
) -> None:
    result = import_products_csv(
        csv_text=(
            "product_name,product_type,brand,category,sku,price_inr,hsn_code,colour_hex\n"
            f"New,filament,AVN Nexora,pla,NEW-1,599,{hsn},{colour_hex}\n"
        ),
        actor=None,
    )
    assert message in result["errors"][0]["error"]
    assert not ProductVariant.objects.filter(sku="NEW-1").exists()


def test_sku_import_keeps_blank_cells_and_needs_a_tax_code(variant: ProductVariant) -> None:
    count, errors = _import(
        ProductVariant,
        "sku,product_slug,price_inr,hsn_code\nPLA-1,pla-plus,649,\nPLA-2,pla-plus,649,\n",
    )
    assert count == 1
    assert "hsn_code" in errors[0]
    variant.refresh_from_db()
    assert (variant.price_inr, variant.hsn_code, variant.colour) == (
        Decimal("649"), "3916", "Black"
    )


def test_export_can_be_imported_again(variant: ProductVariant) -> None:
    text = export_products_csv()
    assert "#101010" in text
    assert "Kept" in text
    result = import_products_csv(csv_text=text, actor=None)
    assert result["errors"] == []


def test_shoppers_see_only_verified_matches_with_live_products(variant: ProductVariant) -> None:
    source = variant.product
    for name, status, live in [
        ("good", "verified", True), ("unchecked", "pending", True), ("draft", "verified", False)
    ]:
        target = Product.objects.create(
            name=name, slug=name, product_type=Product.TYPE_PRINTER, brand=source.brand,
            category=source.category, is_active=live,
        )
        ProductCompatibility.objects.create(
            source_product=source, target_product=target, verification_status=status
        )
    body = APIClient().get("/api/v1/catalog/products/pla-plus/").json()
    assert [row["target_slug"] for row in body["compatible_with"]] == ["good"]


def test_importing_a_product_again_can_remove_its_warranty(variant: ProductVariant) -> None:
    assert variant.product.warranty_months == 12
    text = (
        "product_slug,product_name,product_type,brand,category,sku,price_inr,warranty_months\n"
        "pla-plus,PLA+ Filament,filament,AVN Nexora,pla,PLA-1,599,0\n"
    )
    assert import_products_csv(csv_text=text, actor=None) == {"imported": 1, "errors": []}
    variant.product.refresh_from_db()
    assert variant.product.warranty_months == 0
