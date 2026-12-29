"""What a customer sees first in the shop and in the search."""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from catalog.models import Brand, Category, Product, ProductVariant
from catalog.services import search_suggestions

pytestmark = pytest.mark.django_db


def add(name: str, *, kind: str = "filament", available: bool = True, sku: str = "") -> None:
    brand, _ = Brand.objects.get_or_create(name="AVN Nexora", slug="avn")
    category, _ = Category.objects.get_or_create(name="All", slug="all")
    slug = name.lower().replace(" ", "-").replace("+", "-plus")
    product = Product.objects.create(
        name=name, slug=slug, brand=brand, category=category, product_type=kind,
        made_to_order=available,  # printed to order: can always be bought
    )
    for colour in ("Black", "White"):  # two rows to join: a product must still come once
        ProductVariant.objects.create(
            product=product, sku=f"{sku or slug}-{colour}", title=colour, colour=colour,
            price_inr=100, mrp_inr=100,
        )


def names(query: str) -> list[str]:
    response = APIClient().get(f"/api/v1/catalog/products/?{query}")
    return [row["name"] for row in response.json()["results"]]


@pytest.fixture
def shop() -> None:
    add("ABS Filament", sku="PLA-LIKE")
    add("PLA Glow Filament", available=False)
    add("PLA+ Filament")
    add("Geometric Planter", kind="printed_product")
    add("Turtle Coaster", kind="printed_product")


@pytest.mark.parametrize("words", ["pla", "PLA", "pla%2B"])
def test_the_search_starts_with_what_has_the_name_and_can_be_bought(shop: None, words: str) -> None:
    assert names(f"q={words}")[0] == "PLA+ Filament"


def test_the_whole_order_of_a_search(shop: None) -> None:
    assert names("q=pla") == [
        "PLA+ Filament", "PLA Glow Filament", "Geometric Planter", "ABS Filament",
    ]
    assert [row["name"] for row in search_suggestions("pla")] == names("q=pla")


def test_a_chosen_order_still_counts_and_odd_words_do_no_harm(shop: None) -> None:
    assert names("q=pla&sort=name") == sorted(names("q=pla"))
    assert names("q=(%5B%2B*") == []


def test_the_in_stock_filter_keeps_the_order(shop: None) -> None:
    assert names("q=pla&in_stock=true") == ["PLA+ Filament", "Geometric Planter", "ABS Filament"]
    assert names("in_stock=true")[:2] == ["PLA+ Filament", "ABS Filament"]


def test_the_shop_starts_with_filament_that_can_be_bought(shop: None) -> None:
    assert names("") == [
        "PLA+ Filament", "ABS Filament", "Turtle Coaster", "Geometric Planter",
        "PLA Glow Filament",
    ]
