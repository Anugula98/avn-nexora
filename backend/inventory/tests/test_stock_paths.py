"""P1.3: each stock change writes exactly one movement, and every view shows the same stock."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal
from typing import Any

import pytest
from django.conf import settings
from django.contrib.admin.sites import site
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from cart.models import Cart
from cart.services import add_or_update_cart_item
from common.testing import make_order, make_variant
from inventory.models import (
    NON_LEDGER_TYPES,
    InventoryAdjustment,
    InventoryLevel,
    InventoryMovement,
    InventoryReservation,
    InventoryTransfer,
    InventoryTransferItem,
    PurchaseOrder,
    PurchaseOrderItem,
    Supplier,
    Warehouse,
    WarehouseLocation,
)
from inventory.services import (
    adjust_stock,
    commit_reservation,
    get_available_to_sell,
    get_stock_status_map,
    release_reservation,
    reserve_stock,
)
from inventory.wms_services import (
    approve_adjustment,
    dispatch_transfer,
    get_inventory_reports,
    receive_goods_against_po,
    receive_transfer,
    record_opening_stock,
)
from manufacturing.services import create_spool
from orders.models import Order, OrderLine
from orders.services import cancel_order, create_order_from_cart
from returns.models import ReturnRequest
from returns.services import inspect_and_decide_return

pytestmark = pytest.mark.django_db

ADDRESS = {
    "recipient_name": "A",
    "phone": "9999999999",
    "line1": "MG Rd",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pin_code": "560001",
}


def _warehouse(code: str = "SP-1", **extra) -> Warehouse:
    return Warehouse.objects.create(
        name=code, code=code, city="Bengaluru", state="Karnataka", pin_code="560001", **extra
    )


def _admin() -> User:
    return User.objects.create_superuser(email="stock-su@avnnexora.in", password="x-Su-Pass-2026")


def assert_stock_agrees(variant_id: int) -> None:
    """Ledger, warehouse screens, reports and storefront all show the same numbers."""
    for level in InventoryLevel.objects.filter(variant_id=variant_id):
        ledger = (
            InventoryMovement.objects.filter(
                variant_id=variant_id,
                warehouse_id=level.warehouse_id,
                warehouse_location_id=level.warehouse_location_id,
            )
            .exclude(movement_type__in=NON_LEDGER_TYPES)
            .aggregate(n=Sum("quantity"))["n"]
        )
        assert level.quantity_on_hand == (ledger or 0), level
        held = level.reservations.filter(status="active").aggregate(n=Sum("quantity"))["n"]
        assert level.quantity_reserved == (held or 0), level

    staff = APIClient()
    staff.force_authenticate(
        User.objects.filter(is_superuser=True).first() or _admin()
    )
    active = set(Warehouse.objects.filter(is_active=True).values_list("pk", flat=True))
    storefront = get_available_to_sell(variant_id)
    for url, key in (
        ("/api/v1/admin/inventory/levels/", "available_to_sell"),
        ("/api/v1/admin/inventory/stock/", "available_quantity"),
    ):
        rows = [r for r in staff.get(url).json() if r["variant_id"] == variant_id]
        assert sum(r[key] for r in rows if r["warehouse"] in active) == storefront, url
    shown = get_stock_status_map([variant_id]).get(variant_id, {"available": 0})
    assert shown["available"] == storefront
    public = APIClient().get(f"/api/v1/inventory/availability/{variant_id}/").json()
    assert public["in_stock"] is (storefront > 0)


@contextmanager
def one_movement(variant_id: int, movement_type: str, quantity: int) -> Iterator[None]:
    before = set(InventoryMovement.objects.values_list("pk", flat=True))
    yield
    new = InventoryMovement.objects.exclude(pk__in=before)
    assert [(m.variant_id, m.movement_type, m.quantity) for m in new] == [
        (variant_id, movement_type, quantity)
    ]
    assert_stock_agrees(variant_id)


def _cart_with(variant_id: int, quantity: int) -> Cart:
    cart = Cart.objects.create(session_key="stock-paths")
    add_or_update_cart_item(cart=cart, variant_id=variant_id, quantity=quantity)
    return cart


# --- the listed paths -----------------------------------------------------------------------


def test_manual_adjustment() -> None:
    variant, wh = make_variant(), _warehouse()
    with one_movement(variant.pk, "adjustment_in", 10):
        adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=10)
    with one_movement(variant.pk, "adjustment_out", -3):
        adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=-3)


@pytest.mark.parametrize("in_bin", [False, True])
def test_approved_adjustment(in_bin: bool) -> None:
    variant, wh = make_variant(), _warehouse()
    location = WarehouseLocation.objects.create(warehouse=wh, code="A1", name="A1")
    adjustment = InventoryAdjustment.objects.create(
        variant_id=variant.pk,
        warehouse=wh,
        warehouse_location=location if in_bin else None,
        quantity=4,
        reason="count",
    )
    with one_movement(variant.pk, "adjustment_in", 4):
        approve_adjustment(adjustment, actor=None)


def test_opening_stock_is_recorded_once() -> None:
    variant, wh = make_variant(), _warehouse()
    data = {"variant_id": variant.pk, "warehouse": wh, "location": None, "quantity": 7}
    with one_movement(variant.pk, "opening_stock", 7):
        record_opening_stock(**data, idempotency_key="open-1")
        record_opening_stock(**data, idempotency_key="open-1")


def test_a_different_opening_count_is_refused_not_ignored() -> None:
    variant, wh = make_variant(), _warehouse()
    data = {"variant_id": variant.pk, "warehouse": wh, "location": None}
    record_opening_stock(**data, quantity=0, idempotency_key="open-1")
    with pytest.raises(ValidationError, match="already recorded as 0"):
        record_opening_stock(**data, quantity=7, idempotency_key="open-1")


def test_rows_without_a_count_are_skipped() -> None:
    from inventory.wms_csv import import_wms_csv_text

    variant, wh = make_variant(), _warehouse()
    head = "variant_sku,warehouse_code,quantity_on_hand\n"
    assert import_wms_csv_text("inventory_levels", f"{head}{variant.sku},{wh.code},\n") == (0, [])
    assert import_wms_csv_text("inventory_levels", f"{head}{variant.sku},{wh.code},7\n") == (1, [])
    assert get_available_to_sell(variant.pk) == 7


def test_cart_reservation_and_release() -> None:
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=5)
    with one_movement(variant.pk, "reservation", -2):
        reserve_stock(variant_id=variant.pk, owner_key="session:x", quantity=2)
    assert get_available_to_sell(variant.pk) == 3
    with one_movement(variant.pk, "reservation_release", 2):
        release_reservation(owner_key="session:x")


def test_order_commit_and_cancellation() -> None:
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=5)
    cart = _cart_with(variant.pk, 2)
    with one_movement(variant.pk, "sale", -2):
        order = create_order_from_cart(
            cart=cart, customer_email="p@avnnexora.in", address_data=ADDRESS
        )
    assert get_available_to_sell(variant.pk) == 3
    with one_movement(variant.pk, "sale_cancel", 2):
        cancel_order(order.pk)
        cancel_order(order.pk)
    assert get_available_to_sell(variant.pk) == 5


def test_commit_without_a_reservation() -> None:
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=5)
    with one_movement(variant.pk, "sale", -2):
        commit_reservation(
            owner_key="none", variant_id=variant.pk, quantity=2, reference_id="AVN-X"
        )


def test_return_restock_goes_back_to_the_warehouse_that_shipped(monkeypatch) -> None:
    variant = make_variant()
    first, shipped_from = _warehouse("SP-1"), _warehouse("SP-2")
    adjust_stock(variant_id=variant.pk, warehouse=first, quantity_delta=1)
    adjust_stock(variant_id=variant.pk, warehouse=shipped_from, quantity_delta=9)
    cart = _cart_with(variant.pk, 2)
    order = create_order_from_cart(
        cart=cart, customer_email="r@avnnexora.in", address_data=ADDRESS
    )
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_RETURN_REQUESTED)
    request = ReturnRequest.objects.create(
        order_id=order.pk,
        customer_email=order.customer_email,
        items_json=[{"variant_id": variant.pk, "quantity": 2}],
        reason="defective",
        status=ReturnRequest.STATUS_APPROVED,
    )
    monkeypatch.setattr("returns.services.issue_refund", lambda **kwargs: None)
    monkeypatch.setattr("returns.services.credit_refund", lambda refund, **kwargs: None)
    with one_movement(variant.pk, "customer_return", 2):
        inspect_and_decide_return(
            return_id=request.pk, decision="full_refund", restock_approved=True
        )
    assert InventoryLevel.objects.get(warehouse=shipped_from).quantity_on_hand == 9


@pytest.mark.parametrize("in_bin", [False, True])
def test_transfer(in_bin: bool) -> None:
    variant, source, target = make_variant(), _warehouse("SP-1"), _warehouse("SP-2")
    location = WarehouseLocation.objects.create(warehouse=source, code="A1", name="A1")
    record_opening_stock(
        variant_id=variant.pk,
        warehouse=source,
        location=location if in_bin else None,
        quantity=10,
        idempotency_key="t-open",
    )
    transfer = InventoryTransfer.objects.create(
        transfer_number="TR-1", source_warehouse=source, destination_warehouse=target
    )
    InventoryTransferItem.objects.create(
        inventory_transfer=transfer, variant_id=variant.pk, requested_quantity=4
    )
    stale = InventoryTransfer.objects.get(pk=transfer.pk)
    with one_movement(variant.pk, "transfer_out", -4):
        dispatch_transfer(transfer, actor=None)
    with pytest.raises(ValidationError):  # a double click, not a database error
        dispatch_transfer(stale, actor=None)
    stale = InventoryTransfer.objects.get(pk=transfer.pk)
    with one_movement(variant.pk, "transfer_in", 4):
        receive_transfer(InventoryTransfer.objects.get(pk=transfer.pk), actor=None)
    with pytest.raises(ValidationError):
        receive_transfer(stale, actor=None)
    assert get_available_to_sell(variant.pk) == 10


def test_transfer_takes_stock_from_the_bin_that_has_it() -> None:
    variant, source, target = make_variant(), _warehouse("SP-1"), _warehouse("SP-2")
    full = WarehouseLocation.objects.create(warehouse=source, code="A1", name="A1")
    adjust_stock(variant_id=variant.pk, warehouse=source, quantity_delta=1)
    record_opening_stock(
        variant_id=variant.pk, warehouse=source, location=full, quantity=8, idempotency_key="b"
    )
    transfer = InventoryTransfer.objects.create(
        transfer_number="TR-2", source_warehouse=source, destination_warehouse=target
    )
    InventoryTransferItem.objects.create(
        inventory_transfer=transfer, variant_id=variant.pk, requested_quantity=5
    )
    with one_movement(variant.pk, "transfer_out", -5):
        dispatch_transfer(transfer, actor=None)
    assert InventoryLevel.objects.get(warehouse_location=full).quantity_on_hand == 3


def test_goods_receipt() -> None:
    variant, wh = make_variant(), _warehouse()
    po = PurchaseOrder.objects.create(
        purchase_order_number="PO-1",
        supplier=Supplier.objects.create(name="S", code="s"),
        warehouse=wh,
        status=PurchaseOrder.STATUS_APPROVED,
    )
    item = PurchaseOrderItem.objects.create(
        purchase_order=po, variant_id=variant.pk, ordered_quantity=10
    )
    with one_movement(variant.pk, "purchase_receipt", 6):
        receive_goods_against_po(
            po=po,
            receipt_number="GRN-1",
            items_payload=[
                {"po_item_id": item.pk, "accepted_quantity": 6, "rejected_quantity": 1}
            ],
            actor=None,
        )


def test_manufacturing_consumption() -> None:
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=3)
    with one_movement(variant.pk, "manufacturing_consumption", -1):
        create_spool(
            actor=None,
            data={
                "spool_code": "SP-SPOOL",
                "material_code": "pla",
                "color_name": "Black",
                "starting_weight_g": Decimal("1000.00"),
                "inventory_variant_id": variant.pk,
                "inventory_warehouse_id": wh.pk,
            },
        )


# --- stock must not appear from nowhere, or be shown differently ------------------------------


def test_cancelling_an_order_that_never_took_stock_adds_none() -> None:
    """Orders converted from a B2B purchase order do not commit stock."""
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=5)
    order = make_order()
    OrderLine.objects.create(
        order=order,
        variant_id=variant.pk,
        sku="S",
        name="N",
        variant_title="T",
        quantity=3,
        unit_price_inr=Decimal("1.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="1",
        line_total_inr=Decimal("3.00"),
    )
    cancel_order(order.pk)
    assert get_available_to_sell(variant.pk) == 5
    assert InventoryMovement.objects.count() == 1


def test_report_total_matches_the_storefront_when_a_warehouse_is_closed() -> None:
    variant, open_wh, closed = make_variant(), _warehouse("SP-1"), _warehouse("SP-2")
    adjust_stock(variant_id=variant.pk, warehouse=open_wh, quantity_delta=2)
    adjust_stock(variant_id=variant.pk, warehouse=closed, quantity_delta=7)
    Warehouse.objects.filter(pk=closed.pk).update(is_active=False)
    assert get_available_to_sell(variant.pk) == 2
    assert get_inventory_reports()["total_available_to_sell"] == 2


# --- Django admin has no way around the ledger ------------------------------------------------


@pytest.fixture
def admin_client() -> Client:
    client = Client()
    client.force_login(_admin())
    return client


def _post_form(client: Client, obj, **changes):
    meta = obj._meta
    url = reverse(f"admin:{meta.app_label}_{meta.model_name}_change", args=[obj.pk])
    page = client.get(url)
    data = {}
    if page.status_code == 200 and "adminform" in page.context:
        form = page.context["adminform"].form
        data = {k: "" if v is None else v for k, v in form.initial.items()}
        for formset in page.context["inline_admin_formsets"]:
            management = formset.formset.management_form
            data |= {f"{management.prefix}-{k}": v for k, v in management.initial.items()}
            data[f"{management.prefix}-TOTAL_FORMS"] = management.initial["INITIAL_FORMS"]
            for row in formset.formset.initial_forms:
                data |= {row.add_prefix(k): "" if v is None else v for k, v in row.initial.items()}
                data[row.add_prefix("id")] = row.instance.pk
    return client.post(url, data | changes)


def test_admin_cannot_type_a_stock_quantity(admin_client: Client) -> None:
    variant, wh = make_variant(), _warehouse()
    level = adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=5)
    res = _post_form(
        admin_client, level, quantity_on_hand=99, quantity_reserved=1, quantity_damaged=2
    )
    assert res.status_code == 302
    level.refresh_from_db()
    assert (level.quantity_on_hand, level.quantity_reserved) == (5, 0)
    assert level.quantity_damaged == 2  # blocks units from sale; on-hand does not change
    assert_stock_agrees(variant.pk)
    assert admin_client.get(reverse("admin:inventory_inventorylevel_add")).status_code == 403
    # Opening stock can still be imported: that writes the ledger.
    changelist = admin_client.get(reverse("admin:inventory_inventorylevel_changelist"))
    assert "import-csv" in changelist.content.decode()
    delete = reverse("admin:inventory_inventorylevel_delete", args=[level.pk])
    assert admin_client.post(delete, {"post": "yes"}).status_code == 403


def test_admin_damage_edit_keeps_a_sale_made_meanwhile(admin_client: Client, monkeypatch) -> None:
    variant, wh = make_variant(), _warehouse()
    level = adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=5)
    model_admin = site._registry[InventoryLevel]
    original = type(model_admin).save_model

    def sale_then_save(self, request, obj, form, change):
        commit_reservation(owner_key="n", variant_id=variant.pk, quantity=2, reference_id="A")
        original(self, request, obj, form, change)

    monkeypatch.setattr(type(model_admin), "save_model", sale_then_save)
    assert _post_form(admin_client, level, quantity_damaged=1).status_code == 302
    level.refresh_from_db()
    assert (level.quantity_on_hand, level.quantity_damaged) == (3, 1)


def test_admin_reservations_are_view_only(admin_client: Client) -> None:
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=5)
    hold = reserve_stock(variant_id=variant.pk, owner_key="session:x", quantity=2)
    assert hold is not None
    _post_form(admin_client, hold, quantity=1, status="released")
    admin_client.post(
        reverse("admin:inventory_inventoryreservation_delete", args=[hold.pk]), {"post": "yes"}
    )
    assert InventoryReservation.objects.get(pk=hold.pk).quantity == 2
    assert_stock_agrees(variant.pk)
    assert admin_client.get(reverse("admin:inventory_inventoryreservation_add")).status_code == 403


def test_admin_cannot_mark_an_adjustment_approved_by_hand(admin_client: Client) -> None:
    variant, wh = make_variant(), _warehouse()
    adjustment = InventoryAdjustment.objects.create(
        variant_id=variant.pk, warehouse=wh, quantity=4, reason="count"
    )
    _post_form(admin_client, adjustment, status="approved")
    adjustment.refresh_from_db()
    assert adjustment.status == InventoryAdjustment.STATUS_PENDING

    changelist = reverse("admin:inventory_inventoryadjustment_changelist")
    too_much = InventoryAdjustment.objects.create(
        variant_id=variant.pk, warehouse=wh, quantity=-9, reason="bad"
    )
    admin_client.post(
        changelist,
        {
            "action": "approve_selected_adjustments",
            "_selected_action": [too_much.pk, adjustment.pk],
        },
    )
    adjustment.refresh_from_db()
    assert adjustment.status == InventoryAdjustment.STATUS_APPROVED
    assert get_available_to_sell(variant.pk) == 4
    assert_stock_agrees(variant.pk)

    _post_form(admin_client, adjustment, quantity=40)  # history cannot be rewritten
    adjustment.refresh_from_db()
    assert adjustment.quantity == 4


def test_admin_transfers_move_stock_through_actions_only(admin_client: Client) -> None:
    variant, source, target = make_variant(), _warehouse("SP-1"), _warehouse("SP-2")
    adjust_stock(variant_id=variant.pk, warehouse=source, quantity_delta=5)
    transfer = InventoryTransfer.objects.create(
        transfer_number="TR-A", source_warehouse=source, destination_warehouse=target
    )
    item = InventoryTransferItem.objects.create(
        inventory_transfer=transfer, variant_id=variant.pk, requested_quantity=2
    )
    _post_form(admin_client, transfer, status="received")
    transfer.refresh_from_db()
    assert transfer.status == InventoryTransfer.STATUS_DRAFT

    changelist = reverse("admin:inventory_inventorytransfer_changelist")
    for action, status in (
        ("dispatch_selected", InventoryTransfer.STATUS_IN_TRANSIT),
        ("receive_selected", InventoryTransfer.STATUS_RECEIVED),
    ):
        admin_client.post(changelist, {"action": action, "_selected_action": [transfer.pk]})
        transfer.refresh_from_db()
        assert transfer.status == status
        assert_stock_agrees(variant.pk)
        prefix = "items-0-requested_quantity"
        _post_form(admin_client, transfer, **{prefix: 5})
        item.refresh_from_db()
        assert item.requested_quantity == 2
    assert InventoryLevel.objects.get(warehouse=target).quantity_on_hand == 2


def test_admin_goods_receipts_are_view_only(admin_client: Client) -> None:
    """A receipt typed by hand never reached stock."""
    assert admin_client.get(reverse("admin:inventory_goodsreceipt_changelist")).status_code == 200
    assert admin_client.get(reverse("admin:inventory_goodsreceipt_add")).status_code == 403


def test_admin_menu_links_to_the_live_stock_table() -> None:
    sidebar: dict[str, Any] = settings.UNFOLD["SIDEBAR"]  # type: ignore[assignment]
    links = [str(item["link"]) for group in sidebar["navigation"] for item in group["items"]]
    assert reverse("admin:inventory_inventorylevel_changelist") in links
    assert reverse("admin:inventory_stocklevel_changelist") not in links
