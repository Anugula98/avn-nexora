"""My Orders shows a picture of each item and links to its product."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Brand, Category, Product, ProductVariant
from media_master.models import MediaAsset, MediaLink
from orders.models import Order, OrderLine

pytestmark = pytest.mark.django_db


@pytest.fixture
def buyer() -> User:
    return User.objects.create_user(
        email="pictures@demo.invalid", password="StrongPassword!2026", is_email_verified=True
    )


@pytest.fixture
def black() -> ProductVariant:
    product = Product.objects.create(
        name="PLA+",
        slug="pla-plus",
        product_type="filament",
        brand=Brand.objects.create(name="DEMO", slug="demo"),
        category=Category.objects.create(name="Filaments", slug="filaments"),
    )
    return ProductVariant.objects.create(
        product=product, sku="PLA-BLK", title="Black", price_inr=Decimal("599.00"), hsn_code="3916"
    )


def _order(buyer: User, variant: ProductVariant | None) -> Order:
    order = Order.objects.create(user=buyer, customer_email=buyer.email)
    OrderLine.objects.create(
        order=order,
        variant=variant,
        sku="PLA-BLK",
        name="PLA+",
        variant_title="Black",
        quantity=1,
        unit_price_inr=Decimal("599.00"),
        gst_rate=Decimal("0.00"),
        hsn_code="3916",
        line_total_inr=Decimal("599.00"),
    )
    return order


def _picture(product: Product, name: str, **link: Any) -> None:
    asset = MediaAsset.objects.create(
        asset_code=name, name=name, secure_url=f"https://pictures.invalid/{name}.jpg"
    )
    MediaLink.objects.create(product=product, media_asset=asset, **link)


def _line(buyer: User) -> dict[str, Any]:
    client = APIClient()
    client.force_authenticate(buyer)
    return client.get("/api/v1/orders/").json()[0]["lines"][0]


def test_an_item_links_to_its_product_and_prefers_the_picture_of_its_colour(
    buyer: User, black: ProductVariant
) -> None:
    _order(buyer, black)
    line = _line(buyer)
    assert (line["product_slug"], line["product_type"]) == ("pla-plus", "filament")
    assert line["image_url"] == ""

    white = ProductVariant.objects.create(
        product=black.product, sku="PLA-WHT", title="White", price_inr=Decimal("599.00")
    )
    _picture(black.product, "white", variant=white)
    assert _line(buyer)["image_url"] == ""  # never the picture of another colour
    _picture(black.product, "main", is_primary=True)
    assert "main" in _line(buyer)["image_url"]
    _picture(black.product, "black", variant=black)
    assert "black" in _line(buyer)["image_url"]


def test_a_withdrawn_product_and_a_custom_print_have_no_link(
    buyer: User, black: ProductVariant
) -> None:
    _order(buyer, black)
    Product.objects.update(is_active=False)
    assert _line(buyer)["product_slug"] == ""
    _order(buyer, None)
    line = _line(buyer)
    assert (line["product_slug"], line["product_type"], line["image_url"]) == ("", "", "")


def test_pictures_need_no_query_per_order(buyer: User, black: ProductVariant) -> None:
    _picture(black.product, "main", is_primary=True)
    client = APIClient()
    client.force_authenticate(buyer)

    def queries() -> int:
        with CaptureQueriesContext(connection) as captured:
            assert client.get("/api/v1/orders/").status_code == 200
        return len(captured)

    _order(buyer, black)
    one = queries()
    _order(buyer, black)
    _order(buyer, black)
    assert queries() == one
