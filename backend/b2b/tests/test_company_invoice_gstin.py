"""Every invoice of a company order carries the company's GSTIN, whoever issues it (PROD-115)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from b2b.models import Organisation, PurchaseOrder, PurchaseOrderLineItem
from b2b.services import convert_purchase_order_to_order
from common.testing import give_stock, make_order, make_variant
from invoices.models import Invoice
from invoices.services import ensure_invoices_for_user, issue_invoice_for_order
from orders.models import Order
from payments.models import Payment
from payments.services import initiate_payment, issue_missing_invoices, mark_payment_captured

pytestmark = pytest.mark.django_db
GSTIN = "27AABCU9603R1ZM"


@pytest.fixture(autouse=True)
def _files(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path


@pytest.fixture
def company_order():
    buyer = get_user_model().objects.create_superuser(
        email="buyer@demo.invalid", password="x-Pass-1", phone="9876543210"
    )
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
        created_by=buyer,
        status=PurchaseOrder.STATUS_APPROVED,
        payment_terms=PurchaseOrder.TERMS_PREPAID,
        total_inr=Decimal("200.00"),
    )
    variant = make_variant()
    give_stock(variant.pk)
    PurchaseOrderLineItem.objects.create(
        purchase_order=po,
        variant_id=variant.pk,
        description="Part",
        quantity=2,
        unit_price_inr=Decimal("100.00"),
        line_total_inr=Decimal("200.00"),
    )
    _, order = convert_purchase_order_to_order(po=po, actor=buyer)
    return order


def test_online_payment(company_order, django_capture_on_commit_callbacks):
    payment = initiate_payment(order=company_order)
    with django_capture_on_commit_callbacks(execute=True):
        mark_payment_captured(
            provider_order_id=payment.provider_order_id, provider_payment_id="pay_1"
        )
    assert Invoice.objects.get(order_id=company_order.pk).buyer_gstin == GSTIN


def test_catch_up_job(company_order):
    payment = initiate_payment(order=company_order)
    # The payment is recorded but its invoice job was lost.
    Payment.objects.filter(pk=payment.pk).update(
        status=Payment.STATUS_CAPTURED, captured_at=timezone.now()
    )
    assert issue_missing_invoices(older_than=timedelta()) == 1
    assert Invoice.objects.get(order_id=company_order.pk).buyer_gstin == GSTIN


def test_customer_invoice_list(company_order):
    Order.objects.filter(pk=company_order.pk).update(status=Order.STATUS_PAID)
    ensure_invoices_for_user(company_order.user_id)
    assert Invoice.objects.get(order_id=company_order.pk).buyer_gstin == GSTIN


def test_shop_orders_and_a_given_gstin_are_unchanged(company_order):
    assert issue_invoice_for_order(order_id=make_order().pk).buyer_gstin == ""
    other = "29AABCU9603R1ZI"
    invoice = issue_invoice_for_order(order_id=company_order.pk, buyer_gstin=other)
    assert invoice.buyer_gstin == other
