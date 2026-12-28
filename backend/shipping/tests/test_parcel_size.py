"""The courier hears the size and weight of the parcel from the catalogue, not a standard box."""

from __future__ import annotations

import pytest

from catalog.models import ProductVariant
from common.testing import make_variant
from orders.models import Order, OrderLine
from shipping.services import catalogue_box_cm, catalogue_weight_grams, create_shipment_for_order
from shipping.tests.test_shiprocket import _paid_order

pytestmark = pytest.mark.django_db


def _variant(order: Order) -> ProductVariant:
    variant = order.lines.get().variant
    assert variant is not None
    return variant


def _order(size: str = "21x21x7.5", quantity: int = 1) -> Order:
    order = _paid_order(weight_grams=1297)
    line = order.lines.get()
    product = _variant(order).product
    product.dimensions_cm = size
    product.save()
    OrderLine.objects.filter(pk=line.pk).update(
        quantity=quantity, line_total_inr=line.unit_price_inr * quantity
    )
    return Order.objects.get(pk=order.pk)


def _parcel(order: Order) -> list[tuple[OrderLine, int]]:
    return [(line, line.quantity) for line in order.lines.all()]


@pytest.mark.parametrize(
    ("size", "quantity", "box"),
    [
        ("21x21x7.5", 1, "21x21x7.5"),
        ("21 x 21 x 7.5 cm", 1, "21x21x7.5"),
        ("7.5x21x21", 3, "21x21x22.5"),  # stacked flat, whatever side was written first
        ("", 1, ""),
        ("large", 1, ""),
        ("21x21", 1, ""),
    ],
)
def test_box_of_one_product(size: str, quantity: int, box: str) -> None:
    assert catalogue_box_cm(_parcel(_order(size, quantity))) == box


def test_mixed_products_are_stacked_and_one_without_a_size_gives_no_box() -> None:
    order = _order()
    variant = make_variant("199.00")
    variant.dimensions_cm = "30x10x5"
    parcel = [*_parcel(order), (OrderLine(variant=variant), 2)]
    assert catalogue_box_cm(parcel) == "30x21x17.5"
    variant.dimensions_cm = ""
    assert catalogue_box_cm(parcel) == ""


def test_the_size_of_a_printed_item_is_not_its_box() -> None:
    order = _order("16x9x14")
    product = _variant(order).product
    product.made_to_order = True
    product.save()
    assert catalogue_box_cm(_parcel(Order.objects.get(pk=order.pk))) == ""


def test_the_size_that_was_bought_counts_before_the_product() -> None:
    order = _order()
    variant = _variant(order)
    variant.weight_grams, variant.dimensions_cm = 400, "10x8x6"
    variant.save()
    parcel = _parcel(Order.objects.get(pk=order.pk))
    assert (catalogue_weight_grams(parcel), catalogue_box_cm(parcel)) == (400, "10x8x6")


@pytest.mark.parametrize(
    ("size", "typed", "saved"),
    [
        ("21x21x7.5", "", "21x21x15"),
        ("21x21x7.5", "30x20x10", "30x20x10"),  # staff know the real box
        ("", "", "20x20x20"),
    ],
)
def test_shipment_box(size: str, typed: str, saved: str) -> None:
    order = _order(size, quantity=2)
    shipment = create_shipment_for_order(order_id=order.pk, dimensions_cm=typed)
    assert (shipment.dimensions_cm, shipment.weight_grams) == (saved, 2594)
