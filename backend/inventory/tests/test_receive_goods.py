"""Staff receive supplier goods in Django admin: stock rises and the order closes (PROD-050)."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse

from common.testing import give_stock, make_variant
from inventory.models import (
    GoodsReceipt,
    InventoryLevel,
    InventoryMovement,
    PurchaseOrder,
    PurchaseOrderItem,
    Supplier,
)
from inventory.wms_services import receive_goods_against_po

pytestmark = pytest.mark.django_db
URL = reverse("admin:inventory_purchaseorder_changelist")


@pytest.fixture
def po():
    first, second = make_variant(), make_variant()
    warehouse = give_stock(first.pk, 2).warehouse
    po = PurchaseOrder.objects.create(
        purchase_order_number="PO-7",
        supplier=Supplier.objects.create(name="Parts Co", code="PARTS"),
        warehouse=warehouse,
        status=PurchaseOrder.STATUS_APPROVED,
    )
    po.first = PurchaseOrderItem.objects.create(
        purchase_order=po, variant_id=first.pk, ordered_quantity=10
    )
    po.second = PurchaseOrderItem.objects.create(
        purchase_order=po, variant_id=second.pk, ordered_quantity=5
    )
    return po


@pytest.fixture
def client():
    client = Client()
    client.force_login(
        get_user_model().objects.create_superuser(email="store@demo.invalid", password=None)
    )
    session = client.session
    session["two_step"] = "done"
    session.save()
    return client


def _on_hand(po, item):
    level = InventoryLevel.objects.filter(
        variant_id=item.variant_id, warehouse=po.warehouse, warehouse_location=None
    ).first()
    return level.quantity_on_hand if level else 0


def _receive(client, po, **fields):
    body = {"action": "receive_goods_action", "_selected_action": [str(po.pk)], "apply": "1"}
    return client.post(URL, body | fields)


def test_receiving_raises_stock_and_closes_the_order(client, po):
    form = client.post(URL, {"action": "receive_goods_action", "_selected_action": [str(po.pk)]})
    assert form.status_code == 200 and b"Receive goods for PO-7" in form.content
    assert not GoodsReceipt.objects.exists()

    first = {f"accepted_{po.first.pk}": "4", f"rejected_{po.first.pk}": "1"}
    _receive(client, po, **first, supplier_invoice="SI-1")
    po.refresh_from_db()
    assert po.status == PurchaseOrder.STATUS_PARTIALLY_RECEIVED
    assert (_on_hand(po, po.first), _on_hand(po, po.second)) == (6, 0)
    receipt = GoodsReceipt.objects.get()
    assert (receipt.receipt_number, receipt.supplier_invoice_number) == ("GRN-PO-7-1", "SI-1")
    assert InventoryMovement.objects.get(movement_type="purchase_receipt").quantity == 4

    _receive(client, po, **{f"accepted_{po.first.pk}": "6", f"accepted_{po.second.pk}": "5"})
    po.refresh_from_db()
    assert po.status == PurchaseOrder.STATUS_RECEIVED
    assert (_on_hand(po, po.first), _on_hand(po, po.second)) == (12, 5)

    page = _receive(client, po, **{f"accepted_{po.first.pk}": "1"})
    assert b"only an approved order can be received" in page.content
    assert GoodsReceipt.objects.count() == 2


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({}, b"Enter at least one quantity received"),
        ({"accepted_FIRST": "11"}, b"only 10 remaining"),
        ({"accepted_FIRST": "two"}, b"whole numbers"),
        ({"accepted_FIRST": "-1"}, b"cannot be negative"),
    ],
)
def test_a_wrong_receipt_changes_nothing(client, po, fields, message):
    fields = {k.replace("FIRST", str(po.first.pk)): v for k, v in fields.items()}
    page = _receive(client, po, **fields)
    assert message in page.content
    assert not GoodsReceipt.objects.exists()
    assert _on_hand(po, po.first) == 2


def test_a_draft_order_is_not_received(po):
    PurchaseOrder.objects.filter(pk=po.pk).update(status=PurchaseOrder.STATUS_DRAFT)
    with pytest.raises(ValidationError, match="draft"):
        receive_goods_against_po(
            po=po,
            items_payload=[{"po_item_id": po.first.pk, "accepted_quantity": 1}],
            actor=None,
        )


def test_received_counts_cannot_be_typed_in_the_order_form(client, po):
    page = client.get(reverse("admin:inventory_purchaseorder_change", args=[po.pk]))
    assert page.status_code == 200
    assert b'name="items-0-received_quantity"' not in page.content
    assert b'name="items-0-ordered_quantity"' in page.content
