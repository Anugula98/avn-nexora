from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_CUSTOMER, ROLE_ORDER_MANAGER, ensure_rbac_groups
from cart.models import Cart
from cart.services import add_or_update_cart_item
from catalog.models import Brand, Category, Product, ProductVariant
from checkout.services import create_checkout_session
from common.testing import make_variant
from inventory.models import Warehouse
from inventory.services import adjust_stock
from orders.models import Order, OrderLine
from orders.services import transition
from shipping.models import Shipment, TrackingEvent
from shipping.services import (
    create_shipment_for_order,
    days_until_sent,
    poll_active_shipments,
    record_tracking_event,
)

pytestmark = pytest.mark.django_db


def _make_paid_order() -> Order:
    order = Order.objects.create(
        customer_email="ship@avnnexora.in",
        subtotal_inr=Decimal("1500.00"),
        total_inr=Decimal("1500.00"),
    )
    OrderLine.objects.create(
        order=order,
        variant_id=make_variant("1500.00").pk,
        sku="SHIP-1",
        name="Part",
        variant_title="Std",
        quantity=1,
        unit_price_inr=Decimal("1500.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="8477",
        line_total_inr=Decimal("1500.00"),
    )
    return transition(order.pk, Order.STATUS_PAID, reason="Paid")


def test_fake_provider_paid_to_shipped_to_delivered_and_duplicate_webhook() -> None:
    ensure_rbac_groups()
    cust = User.objects.create_user(
        email="cust2e@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    cust.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    om = User.objects.create_user(
        email="om2e@avnnexora.in", password="StrongPassword!2026", is_email_verified=True
    )
    om.groups.add(Group.objects.get(name=ROLE_ORDER_MANAGER))

    order = _make_paid_order()

    c_client = APIClient()
    c_client.force_authenticate(user=cust)
    assert (
        c_client.post("/api/v1/admin/shipping/shipments/", {"order_id": order.pk}).status_code
        == 403
    )

    om_client = APIClient()
    om_client.force_authenticate(user=om)
    ship_res = om_client.post(
        "/api/v1/admin/shipping/shipments/",
        {"order_id": order.pk, "weight_grams": 1200},
        format="json",
    )
    assert ship_res.status_code == 201
    awb = ship_res.json()["awb_number"]

    order.refresh_from_db()
    assert order.status == Order.STATUS_SHIPPED

    # Polling fallback records in_transit
    assert poll_active_shipments() == 1

    # Duplicate webhook for delivered does not duplicate events
    pub = APIClient()
    for _ in range(2):
        wh_res = pub.post(
            "/api/v1/shipping/webhook/",
            {
                "awb": awb,
                "current_status": "delivered",
                "location": "Bengaluru",
                "event_id": f"deliv-{awb}",
            },
            format="json",
        )
        assert wh_res.status_code == 200

    assert TrackingEvent.objects.filter(event_key=f"deliv-{awb}").count() == 1
    order.refresh_from_db()
    assert order.status == Order.STATUS_DELIVERED

    # Customer tracking timeline
    trk = pub.get(f"/api/v1/orders/{order.order_number}/tracking/?email=ship@avnnexora.in")
    assert trk.status_code == 200
    assert trk.json()["order_status"] == Order.STATUS_DELIVERED
    assert len(trk.json()["shipment"]["events"]) == 2


def test_failed_shipment_retry_does_not_duplicate() -> None:
    order = _make_paid_order()
    failing_prov = MagicMock()
    failing_prov.create_shipment.side_effect = TimeoutError("Shiprocket timeout")

    with pytest.raises(ValidationError, match="Shipment provider error"):
        create_shipment_for_order(order_id=order.pk, provider=failing_prov)

    assert Shipment.objects.filter(order_id=order.pk, status=Shipment.STATUS_FAILED).count() == 1

    # Retry succeeds on the same Shipment row
    shipment = create_shipment_for_order(order_id=order.pk)
    assert Shipment.objects.filter(order_id=order.pk).count() == 1
    assert shipment.status == Shipment.STATUS_CREATED


def test_checkout_degrades_gracefully_on_shipping_provider_timeout() -> None:
    brand = Brand.objects.create(name="GrB", slug="gr-b")
    cat = Category.objects.create(name="GrC", slug="gr-c")
    prod = Product.objects.create(
        name="GrP", slug="gr-p", product_type="filament", brand=brand, category=cat
    )
    var = ProductVariant.objects.create(
        product=prod, sku="GR-1", title="1kg", price_inr=Decimal("1000.00")
    )
    wh = Warehouse.objects.create(
        name="WH", code="GR-WH", city="BLR", state="Karnataka", pin_code="560001"
    )
    adjust_stock(variant_id=var.pk, warehouse=wh, quantity_delta=5)
    cart = Cart.objects.create(session_key="gr-sess")
    add_or_update_cart_item(cart=cart, variant_id=var.pk, quantity=1)

    timeout_prov = MagicMock()
    timeout_prov.check_serviceability.side_effect = TimeoutError("Provider down")

    session = create_checkout_session(
        cart=cart,
        customer_email="grace@avnnexora.in",
        address_data={
            "recipient_name": "G",
            "phone": "9999999999",
            "line1": "MG Rd",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pin_code": "560001",
        },
        shipping_provider=timeout_prov,
    )
    assert session.shipping_inr == Decimal("149.00")
    assert session.estimated_days == 5 + days_until_sent(prod.lead_time_days)


def test_a_late_courier_update_does_not_undo_a_delivery() -> None:
    shipment = create_shipment_for_order(order_id=_make_paid_order().pk)
    assert shipment.awb_number
    for status in ("delivered", "in_transit"):
        record_tracking_event(
            awb_number=shipment.awb_number, courier_status=status, event_key=f"late-{status}"
        )
    shipment.refresh_from_db()
    assert shipment.status == Shipment.STATUS_DELIVERED
