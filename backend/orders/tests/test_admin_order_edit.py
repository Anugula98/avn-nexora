"""PATCH /api/v1/admin/orders/<id>/: staff edit an order's name, delivery estimate and address.

The first version answered 500 on PostgreSQL: it locked the order with FOR UPDATE while joining
the (nullable) shipping address, which PostgreSQL refuses.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ROLE_ORDER_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from orders.models import Order, OrderAddress

pytestmark = pytest.mark.django_db


def _staff(role: str) -> APIClient:
    ensure_rbac_groups()
    user = User.objects.create_user(email=f"{role.lower().replace(' ', '-')}@example.com")
    user.groups.add(Group.objects.get(name=role))
    client = APIClient()
    client.force_authenticate(user)
    return client


def _order(with_address: bool = True) -> Order:
    order = Order.objects.create(
        customer_email="edit-me@example.com",
        customer_name="Old Name",
        subtotal_inr=Decimal("1000.00"),
        tax_inr=Decimal("0.00"),
        total_inr=Decimal("1000.00"),
    )
    if with_address:
        OrderAddress.objects.create(
            order=order,
            recipient_name="Old Name",
            phone="9999999999",
            line1="MG Rd",
            city="Bengaluru",
            state="Karnataka",
            pin_code="560001",
        )
    return order


def _url(order_id: int) -> str:
    return f"/api/v1/admin/orders/{order_id}/"


def test_order_manager_edits_name_estimate_and_address():
    order = _order()
    resp = _staff(ROLE_ORDER_MANAGER).patch(
        _url(order.pk),
        {
            "customer_name": "  New Name ",
            "estimated_days": 5,
            "shipping_address": {"line1": "Brigade Rd", "pin_code": "560025"},
        },
        format="json",
    )
    assert resp.status_code == 200, resp.content
    assert resp.data["customer_name"] == "New Name"

    order.refresh_from_db()
    assert order.customer_name == "New Name"
    assert order.estimated_days == 5
    assert order.expected_delivery_date == timezone.localdate() + timedelta(days=5)
    order.shipping_address.refresh_from_db()
    assert order.shipping_address.line1 == "Brigade Rd"
    assert order.shipping_address.pin_code == "560025"
    assert order.shipping_address.city == "Bengaluru"  # untouched

    log = AuditLog.objects.get(action="update_order_details", object_id=str(order.pk))
    assert log.old_values["customer_name"] == "Old Name"
    assert log.new_values["shipping_address.line1"] == "Brigade Rd"


def test_empty_edit_changes_nothing_and_logs_nothing():
    order = _order()
    resp = _staff(ROLE_ORDER_MANAGER).patch(_url(order.pk), {}, format="json")
    assert resp.status_code == 200
    assert not AuditLog.objects.filter(action="update_order_details").exists()


def test_unknown_order_is_404():
    resp = _staff(ROLE_ORDER_MANAGER).patch(_url(999999), {}, format="json")
    assert resp.status_code == 404


def test_address_edit_on_order_without_address_is_400():
    order = _order(with_address=False)
    resp = _staff(ROLE_ORDER_MANAGER).patch(
        _url(order.pk), {"shipping_address": {"line1": "X"}}, format="json"
    )
    assert resp.status_code == 400


def test_role_without_manage_order_is_refused():
    order = _order()
    resp = _staff(ROLE_FINANCE).patch(_url(order.pk), {"customer_name": "X"}, format="json")
    assert resp.status_code == 403
    order.refresh_from_db()
    assert order.customer_name == "Old Name"
