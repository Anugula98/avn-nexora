"""Pack prices and the About numbers are counted from the products on sale."""

from __future__ import annotations

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from catalog.models import AttributeDefinition, AttributeValue, Brand, Category, Product
from catalog.models import ProductVariant as Variant
from catalog.spools import range_numbers, spool_prices

pytestmark = pytest.mark.django_db


def add(name: str, price: str, weight: str = "", colours=("Black",), **extra) -> Product:
    brand, _ = Brand.objects.get_or_create(name="AVN Nexora", slug="avn")
    category, _ = Category.objects.get_or_create(name="Filaments", slug="filaments")
    slug = name.lower().replace(" ", "-").replace("+", "plus")
    product = Product.objects.create(
        name=name, slug=slug, brand=brand, category=category,
        **{"product_type": "filament", **extra},
    )
    for colour in colours:
        Variant.objects.create(
            product=product, sku=f"{slug}-{colour}", title=colour, colour=colour,
            price_inr=Decimal(price), mrp_inr=Decimal(price),
        )
    if weight:
        definition, _ = AttributeDefinition.objects.get_or_create(
            code="net_weight", defaults={"name": "Net weight"}
        )
        AttributeValue.objects.create(product=product, definition=definition, value=weight)
    return product


def catalogue() -> None:
    add("AVN Nexora PLA+ Filament", "599", "1 kg", ("Black", "White", "Red"))
    add("AVN Nexora PLA+ 5 Spool Pack", "2799", "5 kg (5 × 1 kg spools)")
    add("AVN Nexora PLA+ 10 Spool Pack", "5499", "10 kg (10 × 1 kg spools)")
    add("AVN Nexora ABS Filament", "649", "1 kg")


def test_pack_prices_and_savings() -> None:
    catalogue()
    data = spool_prices()
    assert data and data["label"] == "PLA+"
    rows = [(r["spools"], r["price_inr"], r["each_inr"], r["saving_inr"]) for r in data["rows"]]
    assert rows == [
        (1, "599.00", "599.00", "0.00"),
        (5, "2799.00", "559.80", "196.00"),
        (10, "5499.00", "549.90", "491.00"),
    ]
    assert APIClient().get("/api/v1/catalog/spool-prices/").json() == data


def test_no_packs_or_unknown_size_gives_nothing() -> None:
    add("AVN Nexora PLA+ Filament", "599", "1 kg")
    add("AVN Nexora PLA+ 5 Spool Pack", "2799")  # no net weight: its size is not known
    assert spool_prices() is None
    assert APIClient().get("/api/v1/catalog/spool-prices/").json() == {}


def test_about_numbers_leave_out_what_cannot_be_counted() -> None:
    assert range_numbers() == []
    catalogue()
    assert [(n["label"], n["value"]) for n in range_numbers()] == [
        ("Filament types", "2"), ("Colours of PLA+", "3"), ("Spool size", "1 kg"),
        ("Spools in a pack", "5 and 10"),
    ]
    add("AVN Nexora TPU Filament", "900", "0.5 kg")
    assert "Spool size" not in [n["label"] for n in range_numbers()]


def test_filters_offer_only_product_types_on_sale() -> None:
    def types(query: str = "") -> list[str]:
        data = APIClient().get(f"/api/v1/catalog/facets/{query}").json()
        return [item["value"] for item in data["product_types"]]

    assert types() == []
    catalogue()
    add("Old printer", "9999", product_type="printer", is_active=False)
    assert types() == ["filament"]
    add("Nozzle", "99", product_type="accessory")
    assert types("?product_type=filament") == ["filament", "accessory"]


def test_a_pack_says_whether_it_can_be_bought_now() -> None:
    catalogue()
    Product.objects.filter(name="AVN Nexora PLA+ Filament").update(made_to_order=True)
    data = spool_prices()
    assert data and [row["in_stock"] for row in data["rows"]] == [True, False, False]
