"""A converted purchase order, its payment and its invoice have the same total (PROD-082)."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from b2b.models import Organisation, PurchaseOrder, PurchaseOrderLineItem
from b2b.services import convert_purchase_order_to_order
from checkout.sellers import get_default_seller
from common.testing import give_stock, make_variant
from invoices.services import issue_invoice_for_order
from orders.models import Order

pytestmark = pytest.mark.django_db


def _po(phone: str = "9876543210") -> tuple[PurchaseOrder, object]:
    staff = get_user_model().objects.create_superuser(
        email="boss@demo.invalid", password="x-Pass-1", phone=phone
    )
    org = Organisation.objects.create(
        legal_name="DEMO Pvt Ltd",
        gstin="27AABCU9603R1ZM",
        address_line1="1 Road",
        city="Pune",
        state="Maharashtra",
        pin_code="411018",
        status=Organisation.STATUS_VERIFIED,
    )
    po = PurchaseOrder.objects.create(
        organisation=org,
        po_number="PO-1",
        created_by=staff,
        status=PurchaseOrder.STATUS_APPROVED,
        total_inr=Decimal("1100.05"),
    )
    variant = make_variant()
    give_stock(variant.pk)
    for variant_id, price in ((variant.pk, "1000.00"), (None, "100.05")):
        PurchaseOrderLineItem.objects.create(
            purchase_order=po,
            variant_id=variant_id,
            description="Part",
            quantity=1,
            unit_price_inr=Decimal(price),
            line_total_inr=Decimal(price),
        )
    return po, staff


@pytest.mark.parametrize("gstin", ["29AABCU9603R1ZI", ""])
def test_order_and_invoice_agree(gstin, tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path
    seller = get_default_seller()
    seller.gstin, seller.state_name, seller.state_code = gstin, "Karnataka", "29"
    seller.save()
    po, staff = _po()
    _, order = convert_purchase_order_to_order(po=po, actor=staff)
    invoice = issue_invoice_for_order(order_id=order.pk)
    assert (order.tax_inr, order.total_inr) == (invoice.tax_inr, invoice.total_inr)
    assert order.total_inr == order.subtotal_inr + order.tax_inr
    assert (order.tax_inr > 0) is bool(gstin)
    if gstin:
        assert order.tax_inr == Decimal("198.01")
    assert order.shipping_address.phone == "9876543210"


def test_no_order_without_a_phone_number():
    po, staff = _po(phone="")
    with pytest.raises(ValidationError, match="phone number"):
        convert_purchase_order_to_order(po=po, actor=staff)
    assert not Order.objects.exists()
    _, order = convert_purchase_order_to_order(
        po=po, actor=staff, shipping_address={"phone": "9000000000"}
    )
    assert order.shipping_address.phone == "9000000000"
