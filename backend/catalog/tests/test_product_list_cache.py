"""The finished product list is shared by visitors for a short time (PROD-013)."""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from catalog.models import Brand, Category, Product, ProductVariant

pytestmark = pytest.mark.django_db
URL = "/api/v1/catalog/products/"


@pytest.fixture(autouse=True)
def _short_memory(settings: Any) -> Iterator[None]:
    settings.PRODUCT_LIST_CACHE_SECONDS = 30
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def variant() -> ProductVariant:
    brand = Brand.objects.create(name="AVN Nexora", slug="avn")
    category = Category.objects.create(name="All", slug="all")
    for number in range(13):  # one more than a page
        product = Product.objects.create(
            name=f"Planter {number:02}", slug=f"planter-{number}", brand=brand,
            category=category, product_type="printed_product", made_to_order=True,
        )
        last = ProductVariant.objects.create(
            product=product, sku=f"P-{number}", title="White", price_inr=100, mrp_inr=100,
        )
    return last


def ask(query: str = "", client: APIClient | None = None, **extra: Any) -> tuple[Any, int]:
    """The answer and how many times the database was asked."""
    with CaptureQueriesContext(connection) as queries:
        response = (client or APIClient()).get(f"{URL}{query}", **extra)
    assert response.status_code == 200
    return response.json(), len(queries)


def test_the_second_visitor_gets_the_same_list_without_the_database(
    variant: ProductVariant,
) -> None:
    first, asked = ask()
    second, asked_again = ask()
    assert second == first
    assert len(first["results"]) == 12
    assert asked > 0
    assert asked_again == 0


def test_a_new_price_shows_when_the_time_is_over(variant: ProductVariant) -> None:
    query = "?sort=name&page=2"
    assert Decimal(ask(query)[0]["results"][0]["variants"][0]["price_inr"]) == 100
    ProductVariant.objects.filter(pk=variant.pk).update(price_inr=150, mrp_inr=150)
    assert Decimal(ask(query)[0]["results"][0]["variants"][0]["price_inr"]) == 100
    cache.clear()  # what the 30 seconds do
    assert Decimal(ask(query)[0]["results"][0]["variants"][0]["price_inr"]) == 150


def test_each_page_filter_and_address_has_its_own_list(
    variant: ProductVariant, settings: Any
) -> None:
    settings.ALLOWED_HOSTS = ["*"]
    assert ask()[0] != ask("?page=2")[0]
    assert ask("?category=none")[0]["count"] == 0
    assert ask("?category=all")[0]["count"] == 13
    assert ask(HTTP_HOST="shop.example")[0]["next"].startswith("http://shop.example/")
    assert ask(HTTP_HOST="other.example")[0]["next"].startswith("http://other.example/")


@pytest.mark.parametrize(
    "query",
    ["?q=planter", "?min_price=50", "?made_up=1", "?sort=made_up", "?in_stock=x", "?page=1&page=1"],
)
def test_what_differs_for_everyone_is_not_kept(variant: ProductVariant, query: str) -> None:
    ask(query)
    assert ask(query)[1] > 0


def test_a_signed_in_customer_gets_a_fresh_list(variant: ProductVariant) -> None:
    ask()
    client = APIClient()
    user = get_user_model().objects.create_user("c@example.com", "x")
    client.force_authenticate(user)
    assert ask(client=client)[1] > 0


def test_a_page_that_does_not_exist_is_not_kept(variant: ProductVariant) -> None:
    for _ in range(2):
        assert APIClient().get(f"{URL}?page=99").status_code == 404
    assert ask()[0]["count"] == 13


def test_it_can_be_switched_off(variant: ProductVariant, settings: Any) -> None:
    settings.PRODUCT_LIST_CACHE_SECONDS = 0
    ask()
    assert ask()[1] > 0
