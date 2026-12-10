import ast
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from django.conf import settings
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient

from accounts.models import User
from audit.models import AuditLog
from cart.models import Cart
from cart.services import add_or_update_cart_item
from catalog.models import Brand, Category, Product, ProductVariant
from inventory.models import InventoryLevel, InventoryMovement, Warehouse
from inventory.services import adjust_stock
from orders.models import Order, OrderStatusHistory
from orders.services import (
    ALLOWED_TRANSITIONS,
    cancel_order,
    create_order_from_cart,
    transition,
)

pytestmark = pytest.mark.django_db

ALL_STATUSES = [choice[0] for choice in Order.STATUS_CHOICES]
ALL_TRANSITION_CASES = [
    (src, dst, dst in ALLOWED_TRANSITIONS.get(src, set()))
    for src in ALL_STATUSES
    for dst in ALL_STATUSES
]

SAMPLE_ADDRESS = {
    "recipient_name": "Riya Sharma",
    "phone": "9876543210",
    "line1": "42 Indiranagar 100ft Rd",
    "line2": "",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pin_code": "560038",
}


def _seed_reserved_cart(qty: int = 2) -> tuple[Cart, ProductVariant, Warehouse]:
    brand = Brand.objects.create(name="OrdBrand", slug=f"ord-brand-{qty}")
    cat = Category.objects.create(name="OrdCat", slug=f"ord-cat-{qty}")
    prod = Product.objects.create(
        name="Ord Printer",
        slug=f"ord-printer-{qty}",
        product_type="printer",
        brand=brand,
        category=cat,
    )
    var = ProductVariant.objects.create(
        product=prod,
        sku=f"ORD-SKU-{prod.pk}",
        title="Std",
        price_inr=Decimal("25000.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="8477",
    )
    wh = Warehouse.objects.create(
        name="BLR", code=f"BLR-{prod.pk}", city="Bengaluru", state="KA", pin_code="560001"
    )
    adjust_stock(variant_id=var.pk, warehouse=wh, quantity_delta=5)
    cart = Cart.objects.create(session_key=f"sess-{prod.pk}")
    add_or_update_cart_item(cart=cart, variant_id=var.pk, quantity=qty)
    return cart, var, wh


@pytest.mark.parametrize(("from_status", "to_status", "is_allowed"), ALL_TRANSITION_CASES)
def test_full_transition_table(from_status: str, to_status: str, is_allowed: bool) -> None:
    order = Order.objects.create(customer_email="buyer@avnnexora.in")
    Order.objects.filter(pk=order.pk).update(status=from_status)
    actor = User.objects.create_user(
        email=f"actor-{from_status}-{to_status}@avnnexora.in",
        password="StrongPassword!2026",
        is_email_verified=True,
    )

    if is_allowed:
        updated = transition(order.pk, to_status, actor=actor, reason="Valid step")
        assert updated.status == to_status
        assert OrderStatusHistory.objects.filter(
            order=order, from_status=from_status, to_status=to_status
        ).exists()
        assert AuditLog.objects.filter(model_name="orders.Order", object_id=str(order.pk)).exists()
    else:
        with pytest.raises(ValidationError):
            transition(order.pk, to_status, actor=actor, reason="Invalid step")
        order.refresh_from_db()
        assert order.status == from_status


def test_atomic_order_creation_and_rollback_on_failure() -> None:
    cart, var, wh = _seed_reserved_cart(qty=2)

    # Forced failure mid-transaction rolls back both order and stock
    with patch("orders.services.clear_cart_items", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError, match="boom"):
            create_order_from_cart(
                cart=cart,
                customer_email="atomic@avnnexora.in",
                address_data=SAMPLE_ADDRESS,
            )

    assert Order.objects.count() == 0
    level = InventoryLevel.objects.get(variant_id=var.pk, warehouse=wh)
    assert level.quantity_on_hand == 5
    assert level.quantity_reserved == 2

    # Clean creation commits stock and clears cart
    order = create_order_from_cart(
        cart=cart,
        customer_email="atomic@avnnexora.in",
        address_data=SAMPLE_ADDRESS,
    )
    level.refresh_from_db()
    assert level.quantity_on_hand == 3
    assert level.quantity_reserved == 0
    assert InventoryMovement.objects.filter(
        variant_id=var.pk, movement_type="sale", reference_id=order.order_number
    ).exists()
    assert cart.items.count() == 0


def test_cancel_order_restores_stock_once_even_if_called_twice() -> None:
    cart, var, wh = _seed_reserved_cart(qty=2)
    order = create_order_from_cart(
        cart=cart,
        customer_email="cancel@avnnexora.in",
        address_data=SAMPLE_ADDRESS,
    )

    cancel_order(order.pk, reason="Changed mind")
    cancel_order(order.pk, reason="Double click")

    level = InventoryLevel.objects.get(variant_id=var.pk, warehouse=wh)
    assert level.quantity_on_hand == 5
    assert (
        InventoryMovement.objects.filter(
            variant_id=var.pk,
            movement_type="sale_cancel",
            reference_id=order.order_number,
        ).count()
        == 1
    )


def test_guest_cannot_view_another_persons_order() -> None:
    order = Order.objects.create(
        customer_email="owner@avnnexora.in",
        subtotal_inr=Decimal("1000.00"),
        total_inr=Decimal("1000.00"),
    )
    client = APIClient()

    # Wrong email / no token -> 404
    assert client.get(f"/api/v1/orders/{order.order_number}/").status_code == 404
    assert (
        client.get(f"/api/v1/orders/{order.order_number}/?email=stranger@example.com").status_code
        == 404
    )

    # Matching email or token -> 200
    assert (
        client.get(f"/api/v1/orders/{order.order_number}/?email=owner@avnnexora.in").status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/orders/{order.order_number}/?token={order.lookup_token}").status_code
        == 200
    )


def test_no_direct_order_status_assignment_outside_transition_service() -> None:
    backend_dir = Path(settings.BASE_DIR)
    for py_file in backend_dir.rglob("*.py"):
        if (
            "migrations" in py_file.parts
            or "tests" in py_file.parts
            or ".venv" in py_file.parts
            or py_file.as_posix().endswith("orders/services.py")
        ):
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if (
                        isinstance(target, ast.Attribute)
                        and target.attr == "status"
                        and isinstance(target.value, ast.Name)
                        and "order" in target.value.id.lower()
                    ):
                        pytest.fail(f"Direct order.status assignment found in {py_file}")


def test_cancel_order_with_non_catalogue_line_does_not_touch_stock() -> None:
    """Quote-derived lines have no variant (variant_id NULL since F1; sentinel 0 before).

    Cancelling such an order must not invent stock for a non-existent variant.
    """
    from orders.models import OrderLine

    Warehouse.objects.get_or_create(code="WH-CANCEL", defaults={"name": "Cancel WH"})
    order = Order.objects.create(
        customer_email="quote-cancel@demo.avnnexora.invalid",
        subtotal_inr=Decimal("500.00"),
        total_inr=Decimal("500.00"),
    )
    OrderLine.objects.create(
        order=order,
        variant_id=None,
        sku="QUOTE-Q1",
        name="Custom print",
        variant_title="Custom",
        quantity=2,
        unit_price_inr=Decimal("250.00"),
        gst_rate=Decimal("0"),
        hsn_code="998899",
        line_total_inr=Decimal("500.00"),
    )
    levels_before = InventoryLevel.objects.count()

    cancel_order(order.pk, reason="Customer withdrew")

    order.refresh_from_db()
    assert order.status == Order.STATUS_CANCELLED
    assert InventoryLevel.objects.count() == levels_before
    assert not InventoryMovement.objects.filter(reference_id=order.order_number).exists()
