"""F1: the storefront and the warehouse screens read and write the same stock rows.

Before F1 the cart reserved against the legacy StockLevel table while the warehouse
screens showed InventoryLevel, so a cart hold was invisible to warehouse staff and a
warehouse adjustment did not reach the storefront until a sync ran.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_INVENTORY_MANAGER, ensure_rbac_groups
from catalog.models import Brand, Category, Product, ProductVariant
from inventory.models import Warehouse
from inventory.services import get_stock_status_map

pytestmark = pytest.mark.django_db


def _staff() -> APIClient:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email="wms-f1@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    user.groups.add(Group.objects.get(name=ROLE_INVENTORY_MANAGER))
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _variant() -> ProductVariant:
    brand = Brand.objects.create(name="SS", slug="ss-f1")
    cat = Category.objects.create(name="SS", slug="ss-f1")
    prod = Product.objects.create(
        name="Single Source", slug="single-source-f1", brand=brand, category=cat
    )
    return ProductVariant.objects.create(
        product=prod, sku="SS-F1", title="Std", price_inr=Decimal("100.00")
    )


def _adjust(staff: APIClient, variant: ProductVariant, wh: Warehouse, qty: int) -> int:
    res = staff.post(
        "/api/v1/admin/inventory/adjustments/",
        {"variant_id": variant.pk, "warehouse": wh.pk, "quantity": qty, "reason": "F1 test"},
        format="json",
    )
    assert res.status_code == 201, res.content
    return staff.post(
        f"/api/v1/admin/inventory/adjustments/{res.json()['id']}/approve/"
    ).status_code


def _wms_row(staff: APIClient, variant: ProductVariant) -> dict:
    rows = [
        r
        for r in staff.get("/api/v1/admin/inventory/levels/").json()
        if r["variant_id"] == variant.pk
    ]
    assert len(rows) == 1
    return rows[0]


def test_cart_and_warehouse_share_one_available_quantity() -> None:
    staff = _staff()
    variant = _variant()
    wh = Warehouse.objects.create(
        name="SS", code="SS-F1", city="Bengaluru", state="Karnataka", pin_code="560001"
    )

    # Warehouse adjustment (WMS path) makes the item sellable on the storefront.
    assert get_stock_status_map([variant.pk]) == {}
    assert _adjust(staff, variant, wh, 5) == 200
    assert get_stock_status_map([variant.pk])[variant.pk]["available"] == 5
    assert APIClient().get(f"/api/v1/inventory/availability/{variant.pk}/").json()["in_stock"]

    # Cart reservation (storefront path) is visible on the warehouse screen.
    shopper = APIClient()
    res = shopper.post(
        "/api/v1/cart/items/", {"variant_id": variant.pk, "quantity": 3}, format="json"
    )
    assert res.status_code == 200, res.content
    row = _wms_row(staff, variant)
    assert row["quantity_on_hand"] == 5
    assert row["quantity_reserved"] == 3
    assert row["available_to_sell"] == 2
    assert get_stock_status_map([variant.pk])[variant.pk]["available"] == 2

    # A second shopper cannot take more than the warehouse shows as available.
    other = APIClient()
    too_many = other.post(
        "/api/v1/cart/items/", {"variant_id": variant.pk, "quantity": 3}, format="json"
    )
    assert too_many.status_code == 400

    # A negative warehouse adjustment changes what the storefront shows as in stock.
    assert _adjust(staff, variant, wh, -2) == 200
    assert get_stock_status_map([variant.pk])[variant.pk]["status"] == "out_of_stock"
    assert not APIClient().get(f"/api/v1/inventory/availability/{variant.pk}/").json()["in_stock"]

    # And it cannot remove stock that a cart is holding: clear 400, not a database error.
    assert _adjust(staff, variant, wh, -1) == 400
    assert _wms_row(staff, variant)["quantity_on_hand"] == 3
