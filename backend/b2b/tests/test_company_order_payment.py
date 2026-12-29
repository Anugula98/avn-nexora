"""Company orders take stock, wait by their terms, and ship on credit (PROD-048, PROD-113)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from b2b.models import Organisation, OrganisationMembership, PurchaseOrder, PurchaseOrderLineItem
from b2b.services import convert_purchase_order_to_order
from checkout.models import Seller
from common.testing import give_stock, make_order, make_variant
from integrations.shipping import FakeShippingProvider
from inventory.models import InventoryMovement
from invoices.models import CreditNote, Invoice
from notifications.models import NotificationLog
from orders.models import Order
from orders.serializers import OrderDetailSerializer
from orders.services import cancel_order, transition
from payments.models import Payment, ReconciliationMismatch, Refund
from payments.services import (
    expire_unpaid_orders,
    issue_missing_invoices,
    issue_refund,
    reconcile_payments,
    record_bank_payment,
    refund_cancelled_order,
)
from returns.models import ReturnRequest
from returns.services import inspect_and_decide_return
from shipping.services import create_shipment_for_order

pytestmark = pytest.mark.django_db
GSTIN = "27AABCU9603R1ZM"


@pytest.fixture(autouse=True)
def _files(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path


@pytest.fixture
def boss():
    return get_user_model().objects.create_superuser(
        email="boss@demo.invalid", password="x-Pass-1", phone="9876543210"
    )


@pytest.fixture
def level():
    return give_stock(make_variant().pk, 5)


@pytest.fixture
def po(boss, level):
    org = Organisation.objects.create(
        legal_name="DEMO Pvt Ltd",
        gstin=GSTIN,
        address_line1="1 Road",
        city="Pune",
        state="Maharashtra",
        pin_code="411018",
        status=Organisation.STATUS_VERIFIED,
    )
    po = PurchaseOrder.objects.create(
        organisation=org,
        po_number="PO-1",
        created_by=boss,
        status=PurchaseOrder.STATUS_APPROVED,
        payment_terms=PurchaseOrder.TERMS_NET_30,
        total_inr=Decimal("500.00"),
    )
    for variant_id, quantity, total in ((level.variant_id, 3, "300.00"), (None, 2, "200.00")):
        PurchaseOrderLineItem.objects.create(
            purchase_order=po,
            variant_id=variant_id,
            description="Part",
            quantity=quantity,
            unit_price_inr=Decimal("100.00"),
            line_total_inr=Decimal(total),
        )
    return po


def _order(po, boss, terms=PurchaseOrder.TERMS_NET_30, age=timedelta()):
    po.payment_terms = terms
    po.save()
    _, order = convert_purchase_order_to_order(po=po, actor=boss)
    Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - age)
    order.refresh_from_db()
    return order


def _on_hand(level):
    level.refresh_from_db()
    return level.quantity_on_hand


def _pay(order, boss, **changes):
    values = {"reference": "UTR-1", "received_on": timezone.localdate(), **changes}
    return record_bank_payment(order_id=order.pk, actor=boss, **values)


def test_converting_takes_stock_and_cancelling_returns_it(po, boss, level):
    order = _order(po, boss)
    assert _on_hand(level) == 2
    sale = InventoryMovement.objects.get(movement_type="sale")
    assert (sale.reference_id, sale.quantity) == (order.order_number, -3)
    cancel_order(order.pk, actor=boss)
    assert _on_hand(level) == 5


def test_only_a_shop_order_offers_payment_on_its_page(po, boss):
    """A company pays by bank transfer, so its order has no payment button."""
    company = _order(po, boss, terms=PurchaseOrder.TERMS_PREPAID)
    shop = Order.objects.create(subtotal_inr=Decimal("1.00"), total_inr=Decimal("1.00"))
    assert OrderDetailSerializer(shop).data["can_pay_online"] is True
    assert OrderDetailSerializer(company).data["can_pay_online"] is False
    Order.objects.filter(pk=shop.pk).update(status=Order.STATUS_PAID)
    shop.refresh_from_db()
    assert OrderDetailSerializer(shop).data["can_pay_online"] is False


def test_too_little_stock_refuses_the_whole_order(po, boss, level):
    level.quantity_on_hand = 2
    level.save()
    with pytest.raises(ValidationError, match="Not enough stock for 3 x Part"):
        convert_purchase_order_to_order(po=po, actor=boss)
    po.refresh_from_db()
    assert (po.status, po.order_id) == (PurchaseOrder.STATUS_APPROVED, None)
    assert not Order.objects.exists()
    assert _on_hand(level) == 2


@pytest.mark.parametrize(
    ("terms", "age", "cancelled"),
    [
        (PurchaseOrder.TERMS_PREPAID, timedelta(days=6, hours=23), False),
        (PurchaseOrder.TERMS_PREPAID, timedelta(days=7, hours=1), True),
        (PurchaseOrder.TERMS_NET_15, timedelta(days=90), False),
        (PurchaseOrder.TERMS_NET_45, timedelta(days=90), False),
    ],
)
def test_company_orders_wait_by_their_terms(po, boss, level, terms, age, cancelled):
    order = _order(po, boss, terms, age)
    shop_order = make_order()
    Order.objects.filter(pk=shop_order.pk).update(created_at=timezone.now() - timedelta(minutes=31))
    assert expire_unpaid_orders() == 1 + cancelled  # the shop order always goes
    order.refresh_from_db()
    assert (order.status == Order.STATUS_CANCELLED) is cancelled
    assert _on_hand(level) == (5 if cancelled else 2)


def test_credit_order_ships_and_is_paid_later(
    po, boss, django_capture_on_commit_callbacks
):
    order = _order(po, boss)
    create_shipment_for_order(order_id=order.pk, actor=boss, provider=FakeShippingProvider())
    order.refresh_from_db()
    assert order.status == Order.STATUS_SHIPPED
    with django_capture_on_commit_callbacks(execute=True):
        payment = _pay(order, boss)
    order.refresh_from_db()
    assert order.status == Order.STATUS_SHIPPED
    assert (payment.amount_inr, payment.status) == (order.total_inr, Payment.STATUS_CAPTURED)
    assert Invoice.objects.get(order_id=order.pk).buyer_gstin == GSTIN
    # The daily comparison has nothing to ask the payment gateway about.
    assert reconcile_payments() == 0


def test_only_credit_orders_go_on_without_payment(po, boss):
    for order in (_order(po, boss, PurchaseOrder.TERMS_PREPAID), make_order()):
        with pytest.raises(ValidationError, match="must be paid"):
            create_shipment_for_order(order_id=order.pk, provider=FakeShippingProvider())
        with pytest.raises(ValidationError, match="Illegal status transition"):
            transition(order.pk, Order.STATUS_PROCESSING, actor=boss)


def test_bank_payment_of_a_prepaid_order(po, boss):
    order = _order(po, boss, PurchaseOrder.TERMS_PREPAID, timedelta(days=2))
    yesterday = timezone.localdate() - timedelta(days=1)
    payment = _pay(order, boss, received_on=yesterday)
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert timezone.localdate(payment.captured_at) == yesterday
    with pytest.raises(ValidationError, match="paid already"):
        _pay(order, boss)


def test_bank_payment_is_refused(po, boss):
    order = _order(po, boss)
    for change, message in (
        ({"reference": " "}, "reference"),
        ({"received_on": timezone.localdate() + timedelta(days=1)}, "payment date"),
        ({"received_on": timezone.localdate() - timedelta(days=1)}, "payment date"),
    ):
        with pytest.raises(ValidationError, match=message):
            _pay(order, boss, **change)
    with pytest.raises(ValidationError, match="Only company orders"):
        _pay(make_order(), boss)
    cancel_order(order.pk, actor=boss)
    with pytest.raises(ValidationError, match="cancelled"):
        _pay(order, boss)
    assert not Payment.objects.exists()


def test_refund_of_a_bank_payment_is_left_to_finance(po, boss, django_capture_on_commit_callbacks):
    order = _order(po, boss)
    payment = _pay(order, boss)
    with pytest.raises(ValidationError, match="by bank transfer"):
        issue_refund(order_id=order.pk, amount_inr=Decimal("1.00"), idempotency_key="k")
    with django_capture_on_commit_callbacks(execute=True):
        cancel_order(order.pk, actor=boss)
    mismatch = ReconciliationMismatch.objects.get(payment=payment)
    assert (mismatch.provider_status, mismatch.resolved) == ("refund_due", False)


def test_finance_records_the_payment_in_admin(po, boss):
    order = _order(po, boss)
    client = Client()
    client.force_login(boss)
    url = reverse("admin:orders_order_changelist")

    def listed():
        page = client.get(url, {"company_payment": "credit"})
        return page.context["cl"].queryset.filter(pk=order.pk).exists()

    assert listed()
    body = {"action": "record_bank_payment_action", "_selected_action": [str(order.pk)]}
    assert b"Bank reference" in client.post(url, body).content
    assert not Payment.objects.exists()
    body |= {"apply": "1", "reference": "UTR-9", "received_on": timezone.localdate().isoformat()}
    client.post(url, body)
    assert Payment.objects.get().raw_response_ref == "UTR-9"
    assert not listed()


def test_order_staff_cannot_record_a_payment(po, boss):
    from django.contrib.admin import site
    from django.test import RequestFactory

    request = RequestFactory().get("/")
    request.user = get_user_model().objects.create_user(
        email="packer@demo.invalid", password="x-Pass-1", is_staff=True
    )
    assert "record_bank_payment_action" not in site._registry[Order].get_actions(request)


def _cancelled_and_paid(po, boss, capture):
    order = _order(po, boss)
    with capture(execute=True):  # the invoice is issued once the payment is saved
        payment = _pay(order, boss)
    with capture(execute=True):
        cancel_order(order.pk, actor=boss)
    return order, payment


def test_finance_records_the_bank_refund_of_a_cancelled_order(
    po, boss, django_capture_on_commit_callbacks
):
    order, payment = _cancelled_and_paid(po, boss, django_capture_on_commit_callbacks)
    with pytest.raises(ValidationError, match="by bank transfer"):
        refund_cancelled_order(order_id=order.pk, actor=boss)

    refund = refund_cancelled_order(order_id=order.pk, actor=boss, bank_reference=" UTR-BACK-1 ")

    assert (refund.amount_inr, refund.status) == (Decimal("500.00"), Refund.STATUS_PROCESSED)
    assert refund.provider_refund_id == f"bank-{payment.pk}-UTR-BACK-1"
    payment.refresh_from_db()
    assert payment.status == Payment.STATUS_REFUNDED
    assert CreditNote.objects.get(order_id=order.pk).amount_inr == Decimal("500.00")
    assert not ReconciliationMismatch.objects.filter(resolved=False).exists()
    assert refund_cancelled_order(order_id=order.pk, bank_reference="UTR-BACK-2") is None


def test_a_bank_reference_counts_once_and_only_for_bank_payments(po, boss):
    order = _order(po, boss)
    _pay(order, boss)
    issue_refund(
        order_id=order.pk, amount_inr=Decimal("100.00"), idempotency_key="a", bank_reference="U-7"
    )
    with pytest.raises(ValidationError, match="recorded already"):
        issue_refund(
            order_id=order.pk, amount_inr=Decimal("5"), idempotency_key="b", bank_reference="U-7"
        )
    with pytest.raises(ValidationError, match="cannot exceed"):
        issue_refund(
            order_id=order.pk, amount_inr=Decimal("401"), idempotency_key="c", bank_reference="U-8"
        )
    assert Refund.objects.count() == 1

    card = make_order()
    Payment.objects.create(
        order_id=card.pk,
        provider="razorpay",
        provider_order_id="order_x",
        provider_payment_id="pay_x",
        amount_inr=card.total_inr,
        status=Payment.STATUS_CAPTURED,
    )
    with pytest.raises(ValidationError, match="only for orders paid by bank"):
        issue_refund(
            order_id=card.pk, amount_inr=Decimal("1.00"), idempotency_key="d", bank_reference="U-9"
        )


def test_return_of_a_bank_paid_order_is_refunded_with_its_reference(
    po, boss, django_capture_on_commit_callbacks
):
    order = _order(po, boss)
    with django_capture_on_commit_callbacks(execute=True):
        _pay(order, boss)
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_RETURN_REQUESTED)
    req = ReturnRequest.objects.create(
        order_id=order.pk,
        customer_email=order.customer_email,
        reason="defective",
        items_json=[{"variant_id": None, "quantity": 1}],
        status=ReturnRequest.STATUS_RECEIVED,
    )
    decide = {
        "return_id": req.pk,
        "decision": "partial_refund",
        "refund_amount_inr": Decimal("200.00"),
        "actor": boss,
    }
    with pytest.raises(ValidationError, match="by bank transfer"):
        inspect_and_decide_return(**decide)
    assert not Refund.objects.exists()

    req = inspect_and_decide_return(**decide, bank_reference="UTR-RET-1")

    refund = Refund.objects.get()
    assert (refund.return_request_id, refund.status) == (req.pk, Refund.STATUS_PROCESSED)
    assert CreditNote.objects.get(order_id=order.pk).amount_inr == Decimal("200.00")
    order.refresh_from_db()
    assert order.status == Order.STATUS_RETURNED  # 200 of 500 back: not refunded (PROD-029)


def test_finance_records_the_bank_refund_in_admin(po, boss, django_capture_on_commit_callbacks):
    order, _ = _cancelled_and_paid(po, boss, django_capture_on_commit_callbacks)
    client = Client()
    client.force_login(boss)
    url = reverse("admin:orders_order_changelist")
    body = {"action": "record_bank_refund_action", "_selected_action": [str(order.pk)]}
    page = client.post(url, body)
    assert b"UTR" in page.content and b"500.00" in page.content
    assert not Refund.objects.exists()
    client.post(url, body | {"apply": "1", "reference": "UTR-BACK-9"})
    assert Refund.objects.get().provider_refund_id.endswith("UTR-BACK-9")


def test_a_full_refund_of_a_return_marks_the_order_refunded(
    po, boss, django_capture_on_commit_callbacks
):
    order = _order(po, boss)
    with django_capture_on_commit_callbacks(execute=True):
        _pay(order, boss)
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_RETURN_REQUESTED)
    req = ReturnRequest.objects.create(
        order_id=order.pk,
        customer_email=order.customer_email,
        reason="defective",
        items_json=[{"variant_id": None, "quantity": 1}],
        status=ReturnRequest.STATUS_RECEIVED,
    )
    inspect_and_decide_return(
        return_id=req.pk, decision="full_refund", actor=boss, bank_reference="UTR-FULL"
    )
    order.refresh_from_db()
    assert order.status == Order.STATUS_REFUNDED


def _ask_for_invoice(po, order, boss):
    url = f"/api/v1/b2b/organisations/{po.organisation_id}/orders/{order.pk}/invoice/"
    client = APIClient()
    client.force_authenticate(boss)
    return client.post(url, {}, format="json")


def test_a_prepaid_company_gets_its_invoice_only_after_paying(po, boss):
    """PROD-054: before, a member could take the invoice of an unpaid order."""
    OrganisationMembership.objects.create(organisation=po.organisation, user=boss, role="admin")
    order = _order(po, boss, terms=PurchaseOrder.TERMS_PREPAID)
    refused = _ask_for_invoice(po, order, boss)
    assert (refused.status_code, Invoice.objects.count()) == (400, 0)
    assert "once the order is paid" in refused.json()["detail"]
    _pay(order, boss)
    assert _ask_for_invoice(po, order, boss).status_code == 201


def test_a_cancelled_company_order_gets_no_first_invoice(po, boss):
    OrganisationMembership.objects.create(organisation=po.organisation, user=boss, role="admin")
    order = _order(po, boss)
    cancel_order(order.pk, actor=boss)
    assert _ask_for_invoice(po, order, boss).status_code == 400
    assert not Invoice.objects.exists()


def test_an_order_on_credit_gets_its_invoice_when_it_ships(
    po, boss, django_capture_on_commit_callbacks
):
    order = _order(po, boss)
    with django_capture_on_commit_callbacks(execute=True):
        create_shipment_for_order(order_id=order.pk, provider=FakeShippingProvider(), actor=boss)
    invoice = Invoice.objects.get(order=order)
    assert invoice.buyer_gstin == GSTIN
    with django_capture_on_commit_callbacks(execute=True):
        _pay(order, boss)  # the payment comes later and makes no second one
    assert Invoice.objects.get() == invoice


def test_a_lost_invoice_job_of_a_shipped_credit_order_is_caught_up(po, boss):
    order = _order(po, boss)
    assert issue_missing_invoices(older_than=timedelta()) == 0  # not shipped yet
    create_shipment_for_order(order_id=order.pk, provider=FakeShippingProvider(), actor=boss)
    assert not Invoice.objects.exists()  # the job never ran
    assert issue_missing_invoices(older_than=timedelta()) == 1
    assert Invoice.objects.get().order_id == order.pk


@pytest.mark.parametrize("gstin", ["", "29AABCA0000A1ZT"])
def test_refund_without_an_invoice_gives_a_receipt_unless_gst_applies(po, boss, gstin):
    """PROD-035: a receipt for the customer; with GST finance makes a refund voucher."""
    order = _order(po, boss, terms=PurchaseOrder.TERMS_PREPAID)
    Seller.objects.update(gstin=gstin)
    _pay(order, boss)
    cancel_order(order.pk, actor=boss)
    refund_cancelled_order(order_id=order.pk, actor=boss, bank_reference="UTR-BACK")
    receipts = NotificationLog.objects.filter(subject__startswith="Refund receipt")
    flags = ReconciliationMismatch.objects.filter(
        provider_status="credit_note_missing", resolved=False
    )
    assert (receipts.count(), flags.count()) == ((0, 1) if gstin else (1, 0))
    assert not CreditNote.objects.exists()
    if not gstin:
        receipt = receipts.get()
        assert receipt.recipient == order.customer_email
        for part in (order.order_number, f"₹{order.total_inr}", "UTR-BACK", "not registered"):
            assert part in receipt.body
