"""Products printed after the order: no stock, never sold out, and the product import for them."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import AnonymousUser

from cart.models import Cart
from cart.services import add_or_update_cart_item, get_cart_summary
from catalog.models import Category, Product, ProductVariant
from catalog.services import (
    export_products_csv,
    import_products_csv,
    search_products,
    variants_for_sale_without_stock,
)
from common.testing import give_stock, make_variant
from inventory.models import InventoryLevel, InventoryMovement, InventoryReservation
from inventory.services import (
    commit_reservation,
    get_stock_status_map,
    low_stock_variant_ids,
    reserve_stock,
    restore_committed_stock,
)

pytestmark = pytest.mark.django_db
HEAD = (
    "product_slug,product_name,product_type,brand,category,sku,price_inr,hsn_code,"
    "dimensions_cm,weight_grams,lead_time_days,made_to_order,is_active\n"
)


@pytest.fixture
def printed() -> ProductVariant:
    variant = make_variant()
    Product.objects.filter(pk=variant.product_id).update(
        made_to_order=True, lead_time_days=5, product_type=Product.TYPE_PRINTED_PRODUCT
    )
    variant.refresh_from_db()
    return variant


def _import(rows: str) -> dict:
    return import_products_csv(csv_text=HEAD + rows, actor=AnonymousUser())


def test_it_sells_without_any_stock_and_takes_none(printed) -> None:
    before = InventoryMovement.objects.count()
    cart = Cart.objects.create(session_key="printed-to-order")

    add_or_update_cart_item(cart=cart, variant_id=printed.pk, quantity=5)

    assert get_cart_summary(cart)["items"][0]["stock_status"] == "in_stock"
    assert (
        commit_reservation(
            owner_key=cart.owner_key(), variant_id=printed.pk, quantity=5, reference_id="AVN-1"
        )
        is None
    )
    restore_committed_stock(variant_id=printed.pk, quantity=5, reference_id="AVN-1")
    restore_committed_stock(
        variant_id=printed.pk, quantity=5, reference_id="R-1", movement_type="return"
    )
    assert get_stock_status_map([printed.pk])[printed.pk]["status"] == "in_stock"
    assert not InventoryLevel.objects.filter(variant_id=printed.pk).exists()
    assert InventoryMovement.objects.count() == before


def test_a_hold_from_before_the_switch_is_given_back() -> None:
    variant = make_variant()
    give_stock(variant.pk, 3)
    reserve_stock(variant_id=variant.pk, owner_key="session:a", quantity=2)
    Product.objects.filter(pk=variant.product_id).update(made_to_order=True)

    assert reserve_stock(variant_id=variant.pk, owner_key="session:a", quantity=4) is None

    assert InventoryLevel.objects.get(variant_id=variant.pk).quantity_reserved == 0
    assert not InventoryReservation.objects.filter(
        variant_id=variant.pk, status=InventoryReservation.STATUS_ACTIVE
    ).exists()


def test_it_is_found_as_in_stock_and_never_reported_as_low(printed, client) -> None:
    give_stock(printed.pk, 0)
    assert printed.product in search_products({"in_stock": "true"})
    assert printed.pk not in low_stock_variant_ids()
    assert printed not in variants_for_sale_without_stock(or_low=True)
    data = client.get(f"/api/v1/catalog/products/{printed.product.slug}/").json()
    assert data["made_to_order"] is True
    assert data["variants"][0]["stock_status"] == "in_stock"


def test_the_import_uses_the_category_with_that_name() -> None:
    shelf = Category.objects.create(name="3D Models & Miniatures", slug="3d-printed-products")
    row = "{},Demo Idol,printed_product,AVN Nexora,{},{},499,9503,10 x 8 x 12,180,5,true,true\n"

    result = _import(
        row.format("idol-a", "3D Models & Miniatures", "T-1")
        + row.format("idol-b", "3d-printed-products", "T-2")
    )

    assert result["errors"] == []
    assert Category.objects.count() == 1
    product = Product.objects.get(slug="idol-a")
    assert (product.category, product.made_to_order, product.is_active) == (shelf, True, True)
    assert (product.weight_grams, product.lead_time_days) == (180, 5)
    assert product.dimensions_cm == "10 x 8 x 12"


def test_a_draft_goes_on_sale_only_with_a_price() -> None:
    row = "idol,Demo Idol,printed_product,AVN Nexora,Models,T-1,{},{},,,,true,{}\n"
    assert _import(row.format("", "", "false"))["errors"] == []
    assert not Product.objects.get(slug="idol").is_active

    assert "price_inr is required" in _import(row.format("", "9503", "true"))["errors"][0]["error"]
    assert not Product.objects.get(slug="idol").is_active

    assert _import(row.format("499", "9503", ""))["errors"] == []
    assert not Product.objects.get(slug="idol").is_active  # a price alone does not publish it

    assert _import(row.format("499", "9503", "true"))["errors"] == []
    assert Product.objects.get(slug="idol").is_active
    assert ProductVariant.objects.get(sku="T-1").is_active


def test_a_bad_cell_is_reported_and_the_export_can_be_imported_again(printed) -> None:
    row = "idol,Demo Idol,printed_product,AVN Nexora,Models,T-1,499,9503,,{},5,{},true\n"
    assert "whole number" in _import(row.format("1.5", "true"))["errors"][0]["error"]
    assert "true or false" in _import(row.format("150", "maybe"))["errors"][0]["error"]
    text = export_products_csv()
    assert import_products_csv(csv_text=text, actor=AnonymousUser())["errors"] == []
    printed.product.refresh_from_db()
    assert printed.product.made_to_order
