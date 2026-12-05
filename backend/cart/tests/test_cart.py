from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Brand, Category, Product, ProductVariant
from inventory.models import Warehouse
from inventory.services import adjust_stock

pytestmark = pytest.mark.django_db


def test_guest_cart_merges_on_login_and_revalidates_price() -> None:
    brand = Brand.objects.create(name="CartBrand", slug="cart-brand")
    cat = Category.objects.create(name="CartCat", slug="cart-cat")
    prod = Product.objects.create(
        name="Cart Filament",
        slug="cart-filament",
        product_type="filament",
        brand=brand,
        category=cat,
    )
    var = ProductVariant.objects.create(
        product=prod, sku="CART-FIL-1", title="Black 1kg", price_inr=Decimal("1200.00")
    )
    wh = Warehouse.objects.create(
        name="Delhi Hub", code="DEL-01", city="Delhi", state="DL", pin_code="110001"
    )
    adjust_stock(variant_id=var.pk, warehouse=wh, quantity_delta=10)

    client = APIClient()
    # Guest adds 2 units
    add_res = client.post(
        "/api/v1/cart/items/", {"variant_id": var.pk, "quantity": 2}, format="json"
    )
    assert add_res.status_code == 200
    assert add_res.json()["items"][0]["quantity"] == 2

    # Quantity limit enforced
    over_res = client.post(
        "/api/v1/cart/items/", {"variant_id": var.pk, "quantity": 11}, format="json"
    )
    assert over_res.status_code == 400

    # User logs in -> guest cart merges into user cart
    User.objects.create_user(
        email="shopper@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    login_res = client.post(
        "/api/v1/auth/login/",
        {"email": "shopper@avnnexora.in", "password": "StrongPassword!2026"},
        format="json",
    )
    assert login_res.status_code == 200

    # Price changes in catalog -> reading cart revalidates and warns
    var.price_inr = Decimal("1350.00")
    var.save(update_fields=["price_inr"])

    cart_res = client.get("/api/v1/cart/")
    assert cart_res.status_code == 200
    assert cart_res.json()["items"][0]["quantity"] == 2
    assert cart_res.json()["items"][0]["unit_price_inr"] == "1350.00"
    assert len(cart_res.json()["warnings"]) == 1

    # Wishlist add / list / delete
    w_add = client.post("/api/v1/wishlist/", {"variant_id": var.pk}, format="json")
    assert w_add.status_code == 201
    assert len(w_add.json()) == 1
    w_del = client.delete(f"/api/v1/wishlist/{var.pk}/")
    assert w_del.status_code == 204
