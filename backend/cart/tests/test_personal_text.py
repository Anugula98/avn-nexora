"""A personalised product cannot be ordered without the customer's text, and staff see that text."""

from __future__ import annotations

from importlib import import_module

import pytest
from django.apps import apps
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient

from accounts.models import User
from cart.models import CartItem
from catalog.models import Brand, Category, Product, ProductVariant
from checkout.models import Seller
from notifications.design import order_facts
from orders.models import OrderLine

pytestmark = pytest.mark.django_db
ADDRESS = {
    "recipient_name": "Asha", "phone": "9876543210", "line1": "1 Test Street",
    "city": "Bengaluru", "state": "Karnataka", "pin_code": "560001",
}


@pytest.fixture
def bookmark() -> ProductVariant:
    Seller.objects.get_or_create(defaults={"state_name": "Karnataka", "state_code": "29"})
    product = Product.objects.create(
        name="Personalised Bookmark", slug="personalised-bookmark", product_type="printed_product",
        brand=Brand.objects.create(name="AVN Nexora", slug="avn"),
        category=Category.objects.create(name="Gifts", slug="gifts"),
        made_to_order=True, personal_text_label="Name on the bookmark", personal_text_max=12,
    )
    return ProductVariant.objects.create(
        product=product, sku="BOOK-1", title="Blue", colour="Blue", colour_hex="#0000ff",
        price_inr=199, mrp_inr=199,
    )


def put(client: APIClient, variant: ProductVariant, **body):
    return client.post("/api/v1/cart/items/", {"variant_id": variant.pk, **body}, format="json")


@pytest.mark.parametrize("text", [None, "", "   ", "Thirteen char", "A\x00B", "Hi\u202e"])
def test_a_missing_or_unprintable_text_is_refused(bookmark: ProductVariant, text) -> None:
    client = APIClient()
    answer = put(client, bookmark, **({} if text is None else {"personal_text": text}))
    assert answer.status_code == 400 and "Name on the bookmark" in answer.json()["detail"]
    assert not CartItem.objects.exists()


def test_the_cart_keeps_the_text_when_only_the_number_changes(bookmark: ProductVariant) -> None:
    client = APIClient()
    item = put(client, bookmark, personal_text="  Kavya   R ").json()["items"][0]
    assert item["personal_text"] == "Kavya R"
    assert item["personal_text_label"] == "Name on the bookmark"
    assert (item["product_type"], item["image_url"], item["colour_hex"]) == (
        "printed_product", "", "#0000ff",
    )
    item = put(client, bookmark, quantity=3).json()["items"][0]
    assert (item["personal_text"], item["quantity"]) == ("Kavya R", 3)
    # Another text is another line.
    items = put(client, bookmark, personal_text="काव्या").json()["items"]
    assert [row["personal_text"] for row in items] == ["Kavya R", "काव्या"]


def test_a_text_for_another_product_is_dropped(bookmark: ProductVariant) -> None:
    Product.objects.update(personal_text_label="")
    item = put(APIClient(), bookmark, personal_text="Kavya").json()["items"][0]
    assert item["personal_text"] == ""


def test_the_text_survives_signing_in(bookmark: ProductVariant) -> None:
    client = APIClient()
    put(client, bookmark, personal_text="Kavya")
    User.objects.create_user(
        email="kavya@example.com", password="StrongPassword!2026", is_email_verified=True
    )
    client.post(
        "/api/v1/auth/login/", {"email": "kavya@example.com", "password": "StrongPassword!2026"},
        format="json",
    )
    assert client.get("/api/v1/cart/").json()["items"][0]["personal_text"] == "Kavya"


def test_the_text_reaches_the_order_and_its_email(bookmark: ProductVariant) -> None:
    client = APIClient()
    put(client, bookmark, personal_text="Kavya")
    body = {"customer_email": "kavya@example.com", "address": ADDRESS}
    session = client.post("/api/v1/checkout/sessions/", body, format="json")
    assert session.status_code == 201, session.json()
    token = session.json()["session_token"]
    order = client.post(f"/api/v1/checkout/sessions/{token}/confirm/", {}, format="json")
    assert order.status_code in (200, 201), order.json()
    line = OrderLine.objects.get()
    assert line.personal_text == "Kavya"
    facts = order_facts(line.order.order_number)
    assert facts and facts["lines"][0]["detail"] == "Blue · Your text: Kavya"


def test_a_cart_from_before_the_text_box_cannot_be_ordered(bookmark: ProductVariant) -> None:
    client = APIClient()
    put(client, bookmark, personal_text="Kavya")
    CartItem.objects.update(personal_text="")
    assert "Name on the bookmark" in client.get("/api/v1/cart/").json()["warnings"][0]
    body = {"customer_email": "kavya@example.com", "address": ADDRESS}
    answer = client.post("/api/v1/checkout/sessions/", body, format="json")
    assert answer.status_code == 400 and "Name on the bookmark" in str(answer.json())


def test_the_label_length_limit_is_checked_in_the_admin(bookmark: ProductVariant) -> None:
    bookmark.product.personal_text_max = 121
    with pytest.raises(ValidationError):
        bookmark.product.full_clean()


def test_the_migration_replaces_the_whatsapp_sentence_once(bookmark: ProductVariant) -> None:
    Product.objects.update(
        personal_text_label="",
        description="A slim bookmark. Send us the text on WhatsApp after you order.",
    )
    ask = import_module("catalog.migrations.0026_ask_for_the_text").ask
    ask(apps, None)
    product = Product.objects.get()
    assert (product.personal_text_label, product.personal_text_max) == ("Name on the bookmark", 12)
    assert product.description == (
        "A slim bookmark. Write it in the box before you add it to your cart."
    )
    Product.objects.update(personal_text_label="Our own words")
    ask(apps, None)
    assert Product.objects.get().personal_text_label == "Our own words"
