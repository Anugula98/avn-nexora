"""Checkout when several customers buy at once (PROD-013, load test of 2026-12-27)."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.db import connection, connections, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from cart.models import Cart
from cart.services import add_or_update_cart_item
from catalog.models import Brand, Category, Product, ProductVariant
from checkout.models import Seller
from inventory.models import InventoryLevel, InventoryMovement, InventoryReservation, Warehouse
from inventory.services import adjust_stock, release_expired_reservations, reserve_stock
from orders import services as order_services
from orders.models import Order

pytestmark = pytest.mark.django_db(transaction=True)

ADDRESS = {
    "recipient_name": "Load Buyer",
    "phone": "9999999999",
    "line1": "1st Main",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pin_code": "560001",
}


def _variants(count: int, stock: int) -> list[ProductVariant]:
    Seller.objects.get_or_create(defaults={"state_name": "Karnataka", "state_code": "29"})
    order_services.get_default_channel()  # or two first orders would wait here for each other
    product = Product.objects.create(
        name="Load Filament",
        slug="load-filament",
        product_type="filament",
        brand=Brand.objects.create(name="Load", slug="load"),
        category=Category.objects.create(name="Load", slug="load"),
    )
    godown = Warehouse.objects.create(
        name="BLR", code="LOAD", city="Bengaluru", state="Karnataka", pin_code="560001"
    )
    made = []
    for n in range(count):
        variant = ProductVariant.objects.create(
            product=product, sku=f"LOAD-{n}", title=f"{n}", price_inr=Decimal("1000.00")
        )
        adjust_stock(variant_id=variant.pk, warehouse=godown, quantity_delta=stock)
        made.append(variant)
    return made


def _cart(name: str, variants: list[ProductVariant]) -> Cart:
    cart = Cart.objects.create(session_key=name)
    for variant in variants:
        add_or_update_cart_item(cart=cart, variant_id=variant.pk, quantity=1)
    return cart


def _order(cart: Cart) -> Order:
    return order_services.create_order_from_cart(
        cart=cart, customer_email=f"{cart.session_key}@avnnexora.in", address_data=ADDRESS
    )


def test_stock_is_taken_in_one_order_and_lines_keep_the_cart_order() -> None:
    first, second = _variants(2, stock=5)
    order = _order(_cart("crossed", [second, first]))

    sales = InventoryMovement.objects.filter(movement_type="sale").order_by("pk")
    assert [s.variant_id for s in sales] == [first.pk, second.pk]
    assert [line.variant_id for line in order.lines.order_by("pk")] == [second.pk, first.pk]


@pytest.mark.skipif(connection.vendor != "postgresql", reason="needs row locks")
def test_two_carts_with_the_same_products_the_other_way_round(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each took its first product and waited for the other's: PostgreSQL stopped one of them."""
    first, second = _variants(2, stock=5)
    carts = [_cart("a", [first, second]), _cart("b", [second, first])]
    start, both_hold_one = threading.Barrier(2), threading.Barrier(2)
    seen = threading.local()
    real = order_services.commit_reservation

    def commit_then_meet(**kwargs: Any) -> int | None:
        result = real(**kwargs)
        if not getattr(seen, "met", False):
            seen.met = True
            try:
                both_hold_one.wait(timeout=5)
            except threading.BrokenBarrierError:
                pass  # the other one waits for our lock, as it should
        return result

    monkeypatch.setattr(order_services, "commit_reservation", commit_then_meet)

    def buy(cart: Cart) -> str:
        try:
            connection.ensure_connection()  # slow on some PCs, so not part of the race
            start.wait(timeout=30)
            with transaction.atomic():  # as confirm_checkout_session does
                return _order(cart).order_number
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        numbers = list(pool.map(buy, carts))

    assert len(set(numbers)) == 2
    for level in InventoryLevel.objects.all():
        assert (level.quantity_on_hand, level.quantity_reserved) == (3, 0)


def _checkout(client: APIClient, variant: ProductVariant, quantity: int = 1) -> str:
    added = client.post(
        "/api/v1/cart/items/", {"variant_id": variant.pk, "quantity": quantity}, format="json"
    )
    assert added.status_code == 200
    session = client.post(
        "/api/v1/checkout/sessions/",
        {"customer_email": "last@avnnexora.in", "address": ADDRESS},
        format="json",
    )
    assert session.status_code == 201
    return f"/api/v1/checkout/sessions/{session.json()['session_token']}/confirm/"


def test_the_buyer_of_the_last_pieces_is_not_told_they_are_sold_out() -> None:
    (variant,) = _variants(1, stock=2)
    client = APIClient()
    confirm = _checkout(client, variant, quantity=2)

    assert client.get("/api/v1/cart/").json()["items"][0]["stock_status"] == "in_stock"
    assert client.post(confirm, {}, format="json").status_code == 200


def test_a_buyer_whose_hold_ran_out_is_told_when_somebody_else_took_the_last_piece() -> None:
    (variant,) = _variants(1, stock=1)
    client = APIClient()
    confirm = _checkout(client, variant)
    InventoryReservation.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    assert release_expired_reservations() == 1
    reserve_stock(variant_id=variant.pk, owner_key="somebody-else", quantity=1)

    assert client.get("/api/v1/cart/").json()["items"][0]["stock_status"] == "out_of_stock"
    refused = client.post(confirm, {}, format="json")
    assert refused.status_code == 409
    assert "out of stock" in refused.json()["changes"][0]
    assert Order.objects.count() == 0
