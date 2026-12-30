"""One product with several texts: a cart line each, but one stock hold, price and coupon."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from b2b.models import BulkPriceTier
from cart.models import CartItem, WishlistItem
from cart.tests.test_personal_text import ADDRESS, bookmark, put  # noqa: F401
from catalog.models import Product, ProductVariant
from checkout.models import Seller
from inventory.models import InventoryLevel, InventoryReservation, Warehouse
from inventory.services import adjust_stock
from orders.models import Order, OrderLine
from promotions.models import Coupon
from returns.models import ReturnRequest
from returns.services import returned_items

pytestmark = pytest.mark.django_db


def lines(client: APIClient) -> dict[str, int]:
    rows = client.get("/api/v1/cart/").json()["items"]
    return {row["personal_text"]: row["quantity"] for row in rows}


def line_id(client: APIClient, text: str) -> int:
    rows = client.get("/api/v1/cart/").json()["items"]
    return next(row["line_id"] for row in rows if row["personal_text"] == text)


@pytest.fixture
def cart(bookmark: ProductVariant) -> APIClient:  # noqa: F811
    client = APIClient()
    put(client, bookmark, personal_text="Kavya")
    put(client, bookmark, personal_text="Ravi", quantity=2)
    return client


@pytest.fixture
def stocked(bookmark: ProductVariant) -> ProductVariant:  # noqa: F811
    Product.objects.update(made_to_order=False)
    godown = Warehouse.objects.create(
        name="BLR", code="BLR", city="Bengaluru", state="Karnataka", pin_code="560001"
    )
    adjust_stock(variant_id=bookmark.pk, warehouse=godown, quantity_delta=5)
    return bookmark


def held() -> int:
    active = InventoryReservation.objects.filter(status=InventoryReservation.STATUS_ACTIVE)
    return sum(active.values_list("quantity", flat=True))


def order(client: APIClient, **extra) -> Order:
    body = {"customer_email": "kavya@example.com", "address": ADDRESS, **extra}
    session = client.post("/api/v1/checkout/sessions/", body, format="json")
    assert session.status_code == 201, session.json()
    token = session.json()["session_token"]
    answer = client.post(f"/api/v1/checkout/sessions/{token}/confirm/", {}, format="json")
    assert answer.status_code in (200, 201), answer.json()
    return Order.objects.get()


def test_each_text_has_its_line_and_the_same_text_stays_one(cart, bookmark) -> None:  # noqa: F811
    assert lines(cart) == {"Kavya": 1, "Ravi": 2}
    put(cart, bookmark, personal_text=" Kavya ", quantity=4)
    assert lines(cart) == {"Kavya": 4, "Ravi": 2}


def test_one_line_changes_or_goes_and_the_other_stays(cart, bookmark) -> None:  # noqa: F811
    ravi = line_id(cart, "Ravi")
    assert put(cart, bookmark, line_id=ravi, quantity=5).status_code == 200
    assert lines(cart) == {"Kavya": 1, "Ravi": 5}
    cart.delete(f"/api/v1/cart/items/{bookmark.pk}/?line=nonsense")
    assert lines(cart) == {"Kavya": 1, "Ravi": 5}
    cart.delete(f"/api/v1/cart/items/{bookmark.pk}/?line={ravi}")
    assert lines(cart) == {"Kavya": 1}
    assert put(cart, bookmark, line_id=ravi, quantity=1).status_code == 400
    put(cart, bookmark, personal_text="Ravi")
    cart.delete(f"/api/v1/cart/items/{bookmark.pk}/")  # without a line: the whole product
    assert lines(cart) == {}


def test_a_number_without_a_text_or_line_is_refused(cart, bookmark) -> None:  # noqa: F811
    answer = put(cart, bookmark, quantity=3)
    assert answer.status_code == 400 and "several texts" in answer.json()["detail"]
    assert lines(cart) == {"Kavya": 1, "Ravi": 2}


def test_the_limit_counts_all_texts_together(cart, bookmark) -> None:  # noqa: F811
    assert put(cart, bookmark, personal_text="Asha", quantity=8).status_code == 400
    assert put(cart, bookmark, personal_text="Asha", quantity=7).status_code == 200


def test_another_carts_line_cannot_be_touched(cart, bookmark) -> None:  # noqa: F811
    other, mine = APIClient(), line_id(cart, "Kavya")
    put(other, bookmark, personal_text="Mina")
    assert put(other, bookmark, line_id=mine, quantity=9).status_code == 400
    other.delete(f"/api/v1/cart/items/{bookmark.pk}/?line={mine}")
    assert lines(cart) == {"Kavya": 1, "Ravi": 2} and lines(other) == {"Mina": 1}


def test_a_line_from_before_the_text_box_is_replaced(cart, bookmark) -> None:  # noqa: F811
    CartItem.objects.filter(personal_text="Kavya").update(personal_text="")
    put(cart, bookmark, personal_text="Asha")
    assert lines(cart) == {"Asha": 1, "Ravi": 2}


def test_the_others_stay_when_the_box_was_turned_off(cart, bookmark) -> None:  # noqa: F811
    Product.objects.update(personal_text_label="")
    ravi = CartItem.objects.get(personal_text="Ravi")
    put(cart, bookmark, line_id=ravi.pk, quantity=3)
    assert sorted(CartItem.objects.values_list("quantity", flat=True)) == [1, 3]


def test_signing_in_adds_the_texts_of_both_carts(cart, bookmark) -> None:  # noqa: F811
    user = User.objects.create_user(
        email="kavya@example.com", password="StrongPassword!2026", is_email_verified=True
    )
    home = APIClient()
    home.force_login(user)
    put(home, bookmark, personal_text="Ravi")
    put(home, bookmark, personal_text="Mina")
    cart.post(
        "/api/v1/auth/login/", {"email": user.email, "password": "StrongPassword!2026"},
        format="json",
    )
    assert lines(cart) == {"Kavya": 1, "Ravi": 3, "Mina": 1}
    saved = cart.post(f"/api/v1/cart/items/{bookmark.pk}/save/?line={line_id(cart, 'Ravi')}")
    assert saved.status_code == 200 and lines(cart) == {"Kavya": 1, "Mina": 1}
    assert WishlistItem.objects.get().variant_id == bookmark.pk


def test_the_stock_hold_covers_every_line(stocked: ProductVariant) -> None:
    client = APIClient()
    put(client, stocked, personal_text="Kavya", quantity=2)
    put(client, stocked, personal_text="Ravi", quantity=3)
    assert held() == 5
    assert {row["stock_status"] for row in client.get("/api/v1/cart/").json()["items"]} == {
        "in_stock"
    }
    refused = put(client, stocked, personal_text="Asha")  # a sixth piece
    assert refused.status_code == 400 and held() == 5
    client.delete(f"/api/v1/cart/items/{stocked.pk}/?line={line_id(client, 'Kavya')}")
    assert held() == 3
    order(client)
    level = InventoryLevel.objects.get()
    assert (level.quantity_on_hand, level.quantity_reserved, held()) == (2, 0, 0)


def test_two_lines_take_their_stock_once_each(stocked: ProductVariant) -> None:
    client = APIClient()
    put(client, stocked, personal_text="Kavya", quantity=2)
    put(client, stocked, personal_text="Ravi", quantity=3)
    order(client)
    assert InventoryLevel.objects.get().quantity_on_hand == 0
    found = OrderLine.objects.order_by("pk").values_list("personal_text", "quantity")
    assert list(found) == [("Kavya", 2), ("Ravi", 3)]


def test_the_pack_price_counts_all_texts(cart, bookmark) -> None:  # noqa: F811
    BulkPriceTier.objects.create(variant_id=bookmark.pk, min_quantity=3, unit_price_inr=150)
    cart.get("/api/v1/cart/")
    assert cart.get("/api/v1/cart/").json()["subtotal_inr"] == "450.00"
    assert {line.unit_price_inr for line in order(cart).lines.all()} == {Decimal("150")}


@pytest.mark.exact_money
@pytest.mark.parametrize(("kind", "value", "total"), [
    (Coupon.TYPE_PERCENTAGE, "10", "537.30"), (Coupon.TYPE_FIXED, "100", "497.00"),
])
def test_a_coupon_and_gst_are_counted_once(cart, kind, value, total) -> None:
    seller = Seller.objects.get()
    seller.gstin = "29AABCA0000A1Z5"
    seller.save(update_fields=["gstin"])
    now = timezone.now()
    Coupon.objects.create(
        code="GIFT", discount_type=kind, value=Decimal(value),
        valid_from=now - timedelta(days=1), valid_until=now + timedelta(days=1),
    )
    placed = order(cart, coupon_code="GIFT")
    assert placed.subtotal_inr == Decimal("597")
    taxable = placed.subtotal_inr - placed.discount_inr
    assert taxable == Decimal(total)
    rate = placed.lines.all()[0].gst_rate
    assert rate > 0
    assert abs(placed.tax_inr - (taxable + placed.shipping_inr) * rate / 100) <= Decimal("0.02")
    assert placed.total_inr == taxable + placed.tax_inr + placed.shipping_inr


def test_a_return_names_the_text_that_comes_back(cart, bookmark) -> None:  # noqa: F811
    user = User.objects.create_user(email="kavya@example.com", password="StrongPassword!2026")
    placed = order(cart)
    Order.objects.update(user=user, status=Order.STATUS_DELIVERED)
    from returns.services import get_return_policy

    policy = get_return_policy()
    policy.eligible_product_types = ["printed_product"]
    policy.save()
    client = APIClient()
    client.force_authenticate(user)
    kavya, ravi = placed.lines.order_by("pk")

    def ask(line: OrderLine, quantity: int, variant_id: int = bookmark.pk):
        item = {"variant_id": variant_id, "line_id": line.pk, "quantity": quantity}
        body = {"order_id": placed.pk, "items": [item], "reason": "Broken"}
        return client.post("/api/v1/returns/", body, format="json")

    assert ask(kavya, 2).status_code == 400  # there is only one of it
    assert ask(kavya, 1, variant_id=bookmark.pk + 1).status_code == 400
    assert ask(ravi, 1).status_code == 201
    [(name, _)] = returned_items(ReturnRequest.objects.get())
    assert "“Ravi”" in name and name.endswith("x 1")

    # Staff read the text before they approve, not only the numbers of the order line.
    staff = Client()
    staff.force_login(User.objects.create_superuser(email="staff@example.com", password="x"))
    row = ReturnRequest.objects.get()
    page = staff.get(reverse("admin:returns_returnrequest_change", args=[row.pk]))
    assert page.status_code == 200
    assert "“Ravi”" in page.content.decode() and "“Kavya”" not in page.content.decode()
    assert "line_id" not in page.content.decode()
    found = staff.get(reverse("admin:orders_orderline_changelist"), {"q": "Ravi"})
    assert "Ravi" in found.content.decode() and "Kavya" not in found.content.decode()


def test_adding_again_adds_and_does_not_start_again(cart, bookmark) -> None:  # noqa: F811
    """The shop's button: a second press is one more piece, up to the most for one order."""
    assert put(cart, bookmark, personal_text="Kavya", add=True).status_code == 200
    put(cart, bookmark, personal_text="Asha", quantity=2, add=True)
    assert lines(cart) == {"Kavya": 2, "Ravi": 2, "Asha": 2}
    refused = put(cart, bookmark, personal_text="Kavya", quantity=5, add=True)
    assert refused.status_code == 400
    assert f"already has 6 of {bookmark.product.name}" in refused.json()["detail"]
    assert lines(cart) == {"Kavya": 2, "Ravi": 2, "Asha": 2}


def test_adding_more_than_the_stock_says_what_the_cart_has(stocked: ProductVariant) -> None:
    client = APIClient()
    level = InventoryLevel.objects.get()
    level.quantity_on_hand = 2
    level.save()
    body = {"variant_id": stocked.pk, "quantity": 1, "add": True, "personal_text": "Kavya"}
    for _ in range(2):
        assert client.post("/api/v1/cart/items/", body, format="json").status_code == 200
    refused = client.post("/api/v1/cart/items/", body, format="json")
    assert refused.status_code == 400 and "already has 2 of" in refused.json()["detail"]
    assert lines(client) == {"Kavya": 2}
