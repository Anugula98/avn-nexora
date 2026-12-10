from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CUSTOMER, ROLE_ORDER_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from cart.models import Cart
from cart.services import add_or_update_cart_item, get_cart_summary
from catalog.models import Brand, Category, Product, ProductVariant
from checkout.services import create_checkout_session
from inventory.models import InventoryLevel, Warehouse
from orders.models import Order

User = get_user_model()


@pytest.mark.django_db
def test_b2b_registration_gstin_validation_isolation_and_tier_pricing():
    ensure_rbac_groups()

    org_a_user = User.objects.create_user(email="orga@example.com", password="StrongPassword123!")
    org_a_user.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    org_b_user = User.objects.create_user(email="orgb@example.com", password="StrongPassword123!")
    org_b_user.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    staff = User.objects.create_user(email="b2bstaff@example.com", password="StrongPassword123!")
    staff.groups.add(Group.objects.get(name=ROLE_ORDER_MANAGER))

    client_a = APIClient()
    client_a.force_authenticate(user=org_a_user)
    client_b = APIClient()
    client_b.force_authenticate(user=org_b_user)
    staff_client = APIClient()
    staff_client.force_authenticate(user=staff)

    # 1. Invalid GSTIN is rejected
    bad_gstin = client_a.post(
        "/api/v1/b2b/organisations/register/",
        {
            "legal_name": "Acme Robotics Pvt Ltd",
            "gstin": "INVALID123",
            "address_line1": "Plot 42 MIDC",
            "city": "Pune",
            "state": "Maharashtra",
            "pin_code": "411001",
        },
        format="json",
    )
    assert bad_gstin.status_code == 400
    assert "GSTIN" in bad_gstin.json()["detail"]

    # 2. Valid registration -> pending_verification; staff verifies
    reg_a = client_a.post(
        "/api/v1/b2b/organisations/register/",
        {
            "legal_name": "Acme Robotics Pvt Ltd",
            "gstin": "27AABCU9603R1ZM",
            "address_line1": "Plot 42 MIDC",
            "city": "Pune",
            "state": "Maharashtra",
            "pin_code": "411001",
        },
        format="json",
    )
    assert reg_a.status_code == 201
    org_a_id = reg_a.json()["id"]

    # Customer cannot verify orgs or set tiers (403)
    assert (
        client_a.post(
            f"/api/v1/b2b/admin/organisations/{org_a_id}/verify/",
            {"status": "verified"},
            format="json",
        ).status_code
        == 403
    )

    assert (
        staff_client.post(
            f"/api/v1/b2b/admin/organisations/{org_a_id}/verify/",
            {"status": "verified"},
            format="json",
        ).status_code
        == 200
    )

    # 3. Variant (base 1000.00), bulk tier (qty >= 5 -> 850.00), org A price (750.00)
    brand = Brand.objects.create(name="Nexora", slug="nexora")
    cat = Category.objects.create(name="Filaments", slug="filaments")
    prod = Product.objects.create(
        name="Engineering Filament",
        slug="eng-filament",
        product_type=Product.TYPE_FILAMENT,
        brand=brand,
        category=cat,
    )
    variant = ProductVariant.objects.create(
        product=prod,
        sku="ENG-FIL-1KG",
        title="1kg",
        price_inr=Decimal("1000.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="39169090",
    )
    wh = Warehouse.objects.create(name="Pune", code="PNQ")
    InventoryLevel.objects.create(
        variant_id=variant.pk, warehouse=wh, quantity_on_hand=50, quantity_reserved=0
    )

    assert (
        staff_client.post(
            "/api/v1/b2b/admin/bulk-tiers/",
            {"variant_id": variant.pk, "min_quantity": 5, "unit_price_inr": "850.00"},
            format="json",
        ).status_code
        == 201
    )
    assert (
        staff_client.post(
            f"/api/v1/b2b/admin/organisations/{org_a_id}/prices/",
            {
                "variant_id": variant.pk,
                "min_quantity": 1,
                "negotiated_unit_price_inr": "750.00",
            },
            format="json",
        ).status_code
        == 201
    )

    # 4. Strict data isolation: Org A sees its price list; Org B user gets 403
    prices_a = client_a.get(f"/api/v1/b2b/organisations/{org_a_id}/prices/")
    assert prices_a.status_code == 200
    assert len(prices_a.json()) == 1
    assert prices_a.json()[0]["negotiated_unit_price_inr"] == "750.00"

    assert client_b.get(f"/api/v1/b2b/organisations/{org_a_id}/prices/").status_code == 403
    assert client_b.get(f"/api/v1/b2b/organisations/{org_a_id}/orders/").status_code == 403

    # 5. Cart & checkout apply negotiated price for Org A and bulk tier for Org B
    cart_a = Cart.objects.create(user_id=org_a_user.pk)
    add_or_update_cart_item(cart=cart_a, variant_id=variant.pk, quantity=2)
    summary_a = get_cart_summary(cart_a)
    assert summary_a["items"][0]["unit_price_inr"] == "750.00"
    assert summary_a["subtotal_inr"] == "1500.00"

    session_a = create_checkout_session(
        cart=cart_a,
        customer_email=org_a_user.email,
        address_data={
            "recipient_name": "Acme Buyer",
            "phone": "9876543210",
            "line1": "Plot 42",
            "city": "Pune",
            "state": "Maharashtra",
            "pin_code": "411001",
        },
        user_id=org_a_user.pk,
    )
    assert session_a.subtotal_inr == Decimal("1500.00")

    cart_b = Cart.objects.create(user_id=org_b_user.pk)
    add_or_update_cart_item(cart=cart_b, variant_id=variant.pk, quantity=5)
    summary_b = get_cart_summary(cart_b)
    assert summary_b["items"][0]["unit_price_inr"] == "850.00"
    assert summary_b["subtotal_inr"] == "4250.00"

    # Org A order isolation check
    Order.objects.create(
        user_id=org_a_user.pk,
        customer_email=org_a_user.email,
        subtotal_inr=Decimal("1500.00"),
        tax_inr=Decimal("270.00"),
        total_inr=Decimal("1770.00"),
    )
    Order.objects.create(
        user_id=org_b_user.pk,
        customer_email=org_b_user.email,
        subtotal_inr=Decimal("4250.00"),
        tax_inr=Decimal("765.00"),
        total_inr=Decimal("5015.00"),
    )
    orders_a = client_a.get(f"/api/v1/b2b/organisations/{org_a_id}/orders/")
    assert orders_a.status_code == 200
    assert len(orders_a.json()) == 1
    assert orders_a.json()[0]["user_id"] == org_a_user.pk
    assert AuditLog.objects.filter(model_name="b2b.Organisation").count() >= 2
