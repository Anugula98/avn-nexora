"""Staff operations in Django admin (owner decision 2026-12-12: staff work happens in Django admin).

Found during the staging test: Django admin had no way to ship, deliver, approve a return or
refund, yet let staff type a new order/return status straight into the record (skipping stock,
shipments and the refund itself) and edit payment and refund records by hand.
"""

import uuid
from decimal import Decimal
from unittest import mock

import pytest
from django.contrib import admin
from django.contrib.auth.models import Group
from django.http import HttpRequest
from django.test import Client
from django.urls import reverse

from accounts.models import User
from accounts.rbac import ROLE_FINANCE, ROLE_ORDER_MANAGER, ensure_rbac_groups
from catalog.models import Brand, Category, Product, ProductVariant
from checkout.models import Seller
from inventory.models import Warehouse
from inventory.services import adjust_stock, commit_reservation
from notifications.models import NotificationLog
from orders.models import Order, OrderAddress, OrderLine
from payments.models import Payment, PaymentEvent, ReconciliationMismatch, Refund
from payments.services import initiate_payment, mark_payment_captured
from returns.models import ReturnRequest
from returns.services import create_return_request
from shipping.models import Shipment

pytestmark = pytest.mark.django_db


def _paid_order(tag: str = "a") -> Order:
    Seller.objects.get_or_create(defaults={"state_name": "Karnataka"})
    brand = Brand.objects.create(name=f"SB-{tag}", slug=f"sb-{tag}")
    cat = Category.objects.create(name=f"SC-{tag}", slug=f"sc-{tag}")
    prod = Product.objects.create(
        name=f"SP-{tag}",
        slug=f"sp-{tag}",
        product_type="printer",
        brand=brand,
        category=cat,
        weight_grams=1200,
        dimensions_cm="21x21x7.5",
    )
    var = ProductVariant.objects.create(
        product=prod, sku=f"SA-{tag}", title="Std", price_inr=Decimal("1000.00")
    )
    wh = Warehouse.objects.create(
        name="WH", code=f"SA-WH-{tag}", city="BLR", state="Karnataka", pin_code="560001"
    )
    adjust_stock(variant_id=var.pk, warehouse=wh, quantity_delta=5)
    order = Order.objects.create(
        customer_email=f"staff-admin-{tag}@avnnexora.in",
        subtotal_inr=Decimal("1000.00"),
        tax_inr=Decimal("180.00"),
        total_inr=Decimal("1180.00"),
    )
    OrderAddress.objects.create(
        order=order,
        recipient_name="Test",
        phone="9999999999",
        line1="MG Rd",
        city="Bengaluru",
        state="Karnataka",
        pin_code="560001",
    )
    OrderLine.objects.create(
        order=order,
        variant_id=var.pk,
        sku=var.sku,
        name=prod.name,
        variant_title="Std",
        quantity=1,
        unit_price_inr=Decimal("1000.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="8477",
        line_total_inr=Decimal("1000.00"),
    )
    commit_reservation(  # as checkout does
        owner_key="test", variant_id=var.pk, quantity=1, reference_id=order.order_number
    )
    pay = initiate_payment(order=order)
    mark_payment_captured(provider_order_id=pay.provider_order_id, provider_payment_id=f"pay_{tag}")
    order.refresh_from_db()
    return order


def _staff(*roles: str) -> Client:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email=f"staff-{uuid.uuid4().hex[:8]}@avnnexora.in",
        password="x-Staff-Pass-1",
        is_staff=True,
    )
    for role in roles:
        user.groups.add(Group.objects.get(name=role))
    client = Client()
    client.force_login(user)
    return client


def _act(client: Client, model: str, action: str, ids: list[int] | list[str], **extra: str):
    return client.post(
        reverse(f"admin:{model}_changelist"),
        {"action": action, "_selected_action": [str(i) for i in ids], **extra},
        follow=True,
    )


@pytest.fixture(autouse=True)
def _media(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path


def test_order_status_and_totals_cannot_be_typed_in_admin() -> None:
    model_admin = admin.site._registry[Order]
    readonly = set(model_admin.get_readonly_fields(HttpRequest()))
    assert {"status", "total_inr", "subtotal_inr", "tax_inr", "shipping_inr"} <= readonly
    assert model_admin.has_add_permission(HttpRequest()) is False


def test_ship_then_deliver_from_order_admin() -> None:
    order = _paid_order()
    staff = _staff(ROLE_ORDER_MANAGER)

    _act(staff, "orders_order", "create_shipment_action", [order.pk])
    order.refresh_from_db()
    shipment = Shipment.objects.get(order_id=order.pk)
    assert order.status == Order.STATUS_SHIPPED
    assert shipment.awb_number

    _act(staff, "orders_order", "mark_delivered_action", [order.pk])
    order.refresh_from_db()
    shipment.refresh_from_db()
    assert order.status == Order.STATUS_DELIVERED
    assert shipment.status == Shipment.STATUS_DELIVERED
    history = order.status_history.filter(to_status="delivered")
    assert history.filter(actor_email__startswith="staff-").exists()


def _without_box(order: Order) -> None:
    Product.objects.filter(variants=order.lines.get().variant_id).update(dimensions_cm="")


def test_booking_without_a_known_box_asks_for_it_instead_of_guessing() -> None:
    """Test-key round, 2026-12-29: a printed product was about to be booked as 20x20x20 cm."""
    order = _paid_order()
    _without_box(order)
    staff = _staff(ROLE_ORDER_MANAGER)
    detail = reverse("oms-detail", args=[order.pk])

    page = _act(staff, "orders_order", "create_shipment_action", [order.pk]).content.decode()
    assert "weight and size of the packed parcel" in page
    assert detail in page
    sent = staff.post(reverse("oms-list"), {"action": "ship", "order_id": order.pk})
    assert (sent.status_code, sent["Location"]) == (302, detail)
    assert not Shipment.objects.exists()

    form = staff.get(detail).content.decode()
    assert 'name="weight_grams"' in form
    assert 'value="1200"' in form
    assert "Measure this one" in form
    parcel = {"weight_grams": "1657", "length_cm": "21", "breadth_cm": "21", "height_cm": "15.5"}
    staff.post(detail, {"action": "ship", **parcel})
    shipment = Shipment.objects.get(order_id=order.pk)
    assert (shipment.weight_grams, shipment.dimensions_cm) == (1657, "21x21x15.5")
    order.refresh_from_db()
    assert order.status == Order.STATUS_SHIPPED


@pytest.mark.parametrize(
    "wrong", [{"weight_grams": ""}, {"weight_grams": "0"}, {"height_cm": "nan"}, {"length_cm": "0"}]
)
def test_a_wrong_parcel_size_books_nothing(wrong: dict[str, str]) -> None:
    order = _paid_order()
    parcel = {"weight_grams": "900", "length_cm": "21", "breadth_cm": "21", "height_cm": "8"}
    _staff(ROLE_ORDER_MANAGER).post(
        reverse("oms-detail", args=[order.pk]), {"action": "ship", **parcel, **wrong}
    )
    assert not Shipment.objects.exists()


def test_the_order_list_books_a_known_parcel_with_one_click() -> None:
    order = _paid_order()
    _staff(ROLE_ORDER_MANAGER).post(
        reverse("oms-list"), {"action": "ship", "order_id": order.pk}
    )
    shipment = Shipment.objects.get(order_id=order.pk)
    assert (shipment.weight_grams, shipment.dimensions_cm) == (1200, "21x21x7.5")


def test_deliver_refuses_order_that_has_not_shipped() -> None:
    order = _paid_order()
    resp = _act(_staff(ROLE_ORDER_MANAGER), "orders_order", "mark_delivered_action", [order.pk])
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert "not shipped" in resp.content.decode().lower()


def test_order_actions_need_order_permission() -> None:
    order = _paid_order()
    _act(_staff(ROLE_FINANCE), "orders_order", "create_shipment_action", [order.pk])
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert not Shipment.objects.filter(order_id=order.pk).exists()


def _delivered_with_return(tag: str = "r") -> tuple[Order, ReturnRequest]:
    order = _paid_order(tag)
    staff = _staff(ROLE_ORDER_MANAGER)
    _act(staff, "orders_order", "create_shipment_action", [order.pk])
    _act(staff, "orders_order", "mark_delivered_action", [order.pk])
    line = order.lines.get()
    req = create_return_request(
        order_id=order.pk,
        items=[{"variant_id": line.variant_id, "quantity": 1}],
        reason="defective",
    )
    return order, req


def test_return_status_cannot_be_typed_in_admin() -> None:
    model_admin = admin.site._registry[ReturnRequest]
    readonly = set(model_admin.get_readonly_fields(HttpRequest()))
    assert {"status", "refund_amount_inr", "return_awb", "order"} <= readonly
    assert model_admin.has_add_permission(HttpRequest()) is False


def test_approve_and_partial_refund_from_return_admin() -> None:
    order, req = _delivered_with_return()
    _act(_staff(ROLE_ORDER_MANAGER), "returns_returnrequest", "approve_return_action", [req.pk])
    req.refresh_from_db()
    assert req.status == ReturnRequest.STATUS_APPROVED

    finance = _staff(ROLE_FINANCE)
    form = _act(finance, "returns_returnrequest", "refund_return_action", [req.pk])
    assert b"refund_amount_inr" in form.content  # asks for the decision first, refunds nothing
    assert not Refund.objects.exists()

    _act(
        finance,
        "returns_returnrequest",
        "refund_return_action",
        [req.pk],
        apply="1",
        decision="partial_refund",
        refund_amount_inr="100.00",
        notes="Scuffed box",
    )
    req.refresh_from_db()
    order.refresh_from_db()
    refund = Refund.objects.get()
    assert refund.amount_inr == Decimal("100.00")
    assert req.status == ReturnRequest.STATUS_REFUNDED
    # A part refund leaves the order returned (PROD-029); its payment is partially refunded.
    assert order.status == Order.STATUS_RETURNED


def test_a_return_can_be_approved_when_the_courier_does_not_collect_it() -> None:
    """Test-key round, 2026-12-29: Delhivery refused the pickup, so the return was stuck."""
    order, req = _delivered_with_return()
    seller = order.seller
    seller.address, seller.contact_phone = "12 Demo Street, Bengaluru 560001", "+91 90000 00000"
    seller.save()
    staff = _staff(ROLE_ORDER_MANAGER, ROLE_FINANCE)
    with mock.patch("returns.services.get_shipping_provider") as courier:
        _act(staff, "returns_returnrequest", "approve_return_customer_sends_action", [req.pk])
    courier.assert_not_called()
    req.refresh_from_db()
    order.refresh_from_db()
    assert (req.status, req.return_awb) == (ReturnRequest.STATUS_APPROVED, "")
    assert order.status == Order.STATUS_RETURN_REQUESTED
    mail = NotificationLog.objects.get(subject__startswith="Return approved")
    assert mail.recipient == order.customer_email
    assert "12 Demo Street" in mail.body

    form = _act(staff, "returns_returnrequest", "refund_return_action", [req.pk]).content.decode()
    assert "SP-r - Std (SA-r) x 1: INR 1180.00" in form  # with GST, as the customer paid it


def test_no_return_address_no_approval() -> None:
    order, req = _delivered_with_return()
    Seller.objects.filter(pk=order.seller_id).update(address=" ")
    staff = _staff(ROLE_ORDER_MANAGER)
    _act(staff, "returns_returnrequest", "approve_return_customer_sends_action", [req.pk])
    req.refresh_from_db()
    assert req.status == ReturnRequest.STATUS_REQUESTED


def test_refund_action_takes_one_return_at_a_time() -> None:
    _, req1 = _delivered_with_return("r1")
    _, req2 = _delivered_with_return("r2")
    staff = _staff(ROLE_ORDER_MANAGER, ROLE_FINANCE)
    _act(staff, "returns_returnrequest", "approve_return_action", [req1.pk, req2.pk])
    resp = _act(
        staff,
        "returns_returnrequest",
        "refund_return_action",
        [req1.pk, req2.pk],
        apply="1",
        decision="full_refund",
    )
    assert not Refund.objects.exists()
    assert "one return at a time" in resp.content.decode().lower()


def test_refund_action_needs_finance_permission() -> None:
    _, req = _delivered_with_return()
    staff = _staff(ROLE_ORDER_MANAGER)
    _act(staff, "returns_returnrequest", "approve_return_action", [req.pk])
    _act(
        staff,
        "returns_returnrequest",
        "refund_return_action",
        [req.pk],
        apply="1",
        decision="full_refund",
    )
    assert not Refund.objects.exists()


@pytest.mark.parametrize("model", [Payment, PaymentEvent, Refund])
def test_payment_records_are_read_only_in_admin(model) -> None:
    model_admin = admin.site._registry[model]
    request = type("R", (), {"user": User(is_superuser=True, is_staff=True, is_active=True)})()
    assert model_admin.has_add_permission(request) is False
    assert model_admin.has_change_permission(request) is False
    assert model_admin.has_delete_permission(request) is False


def test_reconciliation_mismatch_only_resolved_is_editable() -> None:
    model_admin = admin.site._registry[ReconciliationMismatch]
    request = type("R", (), {"user": User(is_superuser=True, is_staff=True, is_active=True)})()
    assert model_admin.has_add_permission(request) is False
    assert model_admin.has_delete_permission(request) is False
    editable = {f.name for f in ReconciliationMismatch._meta.fields} - set(
        model_admin.get_readonly_fields(request)
    )
    assert editable <= {"id", "resolved"}


def test_csv_import_cannot_create_payment_records() -> None:
    from django.core.files.uploadedfile import SimpleUploadedFile

    client = Client()
    client.force_login(
        User.objects.create_superuser(email="root-import@avnnexora.in", password="x-Root-Pass-1")
    )
    csv_file = SimpleUploadedFile(
        "refunds.csv", b"provider_refund_id,amount_inr,status\nrfnd_fake,999.00,processed\n"
    )
    resp = client.post(
        reverse("admin:payments_refund_import_csv_action"), {"csv_file": csv_file}, follow=True
    )
    assert not Refund.objects.exists()
    assert resp.status_code == 403  # refused before the file is read, even for a superuser


@pytest.mark.parametrize("query", ["", "?status__exact=approved"])
def test_submitting_the_refund_form_twice_says_it_is_already_refunded(query) -> None:
    """Staging, 2026-12-13: the second submit said "select a single return", as if it had failed."""
    _, req = _delivered_with_return()
    staff = _staff(ROLE_ORDER_MANAGER, ROLE_FINANCE)
    _act(staff, "returns_returnrequest", "approve_return_action", [req.pk])
    url = reverse("admin:returns_returnrequest_changelist") + query
    form = {
        "action": "refund_return_action",
        "_selected_action": [str(req.pk)],
        "apply": "1",
        "decision": "partial_refund",
        "refund_amount_inr": "100.00",
    }
    staff.post(url, form, follow=True)
    page = staff.post(url, form, follow=True).content.decode()
    assert Refund.objects.count() == 1
    assert f"Return #{req.pk} is already refunded (INR 100.00)" in page
    assert "select a single return" not in page
