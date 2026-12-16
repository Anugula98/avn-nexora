from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from catalog.models import Brand, Category, Product, ProductVariant
from checkout.models import Seller
from common.testing import make_order, make_variant
from inventory.models import InventoryLevel, Warehouse
from inventory.services import adjust_stock
from invoices.models import CreditNote
from invoices.services import issue_invoice_for_order
from orders.models import Order, OrderAddress, OrderLine
from orders.services import transition
from payments.models import Payment, ReconciliationMismatch, Refund
from payments.services import initiate_payment, issue_refund, mark_payment_captured
from returns.services import (
    approve_return_request,
    create_return_request,
    file_warranty_claim,
    inspect_and_decide_return,
    register_warranty,
)

pytestmark = pytest.mark.django_db


def _setup_delivered_order(
    product_type: str = "printer",
) -> tuple[Order, ProductVariant, Warehouse]:
    Seller.objects.get_or_create(defaults={"state_name": "Karnataka"})
    brand = Brand.objects.create(name=f"RetB-{product_type}", slug=f"ret-b-{product_type}")
    cat = Category.objects.create(name=f"RetC-{product_type}", slug=f"ret-c-{product_type}")
    prod = Product.objects.create(
        name=f"RetP-{product_type}",
        slug=f"ret-p-{product_type}",
        product_type=product_type,
        brand=brand,
        category=cat,
    )
    var = ProductVariant.objects.create(
        product=prod, sku=f"RET-SKU-{prod.pk}", title="Std", price_inr=Decimal("1000.00")
    )
    wh = Warehouse.objects.create(
        name="WH", code=f"RET-WH-{prod.pk}", city="BLR", state="Karnataka", pin_code="560001"
    )
    adjust_stock(variant_id=var.pk, warehouse=wh, quantity_delta=5)

    order = Order.objects.create(
        customer_email="ret@avnnexora.in",
        subtotal_inr=Decimal("1000.00"),
        tax_inr=Decimal("180.00"),
        total_inr=Decimal("1180.00"),
    )
    OrderAddress.objects.create(
        order=order,
        recipient_name="Ret",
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
    pay = initiate_payment(order=order)
    mark_payment_captured(provider_order_id=pay.provider_order_id, provider_payment_id="pay_ret_1")
    issue_invoice_for_order(order_id=order.pk)
    transition(order.pk, Order.STATUS_PROCESSING)
    transition(order.pk, Order.STATUS_SHIPPED)
    transition(order.pk, Order.STATUS_DELIVERED)
    return order, var, wh


def test_partial_refund_idempotency_and_over_refund_rejected(tmp_path, settings) -> None:
    settings.MEDIA_ROOT = tmp_path
    order, var, wh = _setup_delivered_order("printer")

    # Partial refund + idempotent repeat
    r1 = issue_refund(order_id=order.pk, amount_inr=Decimal("500.00"), idempotency_key="idem-ref-1")
    r2 = issue_refund(order_id=order.pk, amount_inr=Decimal("500.00"), idempotency_key="idem-ref-1")
    assert r1.pk == r2.pk
    assert Refund.objects.filter(payment=r1.payment).count() == 1
    assert r1.payment.status == Payment.STATUS_PARTIALLY_REFUNDED

    # Exceeding paid amount is rejected
    with pytest.raises(ValidationError, match="cannot exceed paid amount"):
        issue_refund(
            order_id=order.pk, amount_inr=Decimal("700.00"), idempotency_key="idem-ref-over"
        )


def test_return_policy_window_ineligible_type_and_restock_only_after_inspection(
    tmp_path, settings
) -> None:
    settings.MEDIA_ROOT = tmp_path

    # Ineligible product type rejected. This was filament until the owner's returns policy of
    # 2026-12-16 allowed unopened filament and resin back (test_warranty_shipping.py).
    fil_order, fil_var, _ = _setup_delivered_order("service")
    with pytest.raises(ValidationError, match="not eligible for return"):
        create_return_request(
            order_id=fil_order.pk,
            items=[{"variant_id": fil_var.pk, "quantity": 1}],
            reason="defective",
        )

    # Outside policy window rejected
    prn_order, prn_var, wh = _setup_delivered_order("printer")
    with pytest.raises(ValidationError, match="window"):
        create_return_request(
            order_id=prn_order.pk,
            items=[{"variant_id": prn_var.pk, "quantity": 1}],
            reason="defective",
            delivered_at=timezone.now() - timedelta(days=15),
        )

    # Valid return -> approve -> inspect with restock_approved=True
    ret = create_return_request(
        order_id=prn_order.pk,
        items=[{"variant_id": prn_var.pk, "quantity": 1}],
        reason="defective",
    )
    approved = approve_return_request(return_id=ret.pk)
    assert approved.return_awb.startswith("RET-")

    before_stock = InventoryLevel.objects.get(variant_id=prn_var.pk, warehouse=wh).quantity_on_hand
    decided = inspect_and_decide_return(
        return_id=ret.pk,
        decision="partial_refund",
        refund_amount_inr=Decimal("590.00"),
        restock_approved=True,
        notes="Minor scratch, restockable",
    )
    assert decided.status == "refunded"
    assert CreditNote.objects.filter(order_id=prn_order.pk).exists()
    after_stock = InventoryLevel.objects.get(variant_id=prn_var.pk, warehouse=wh).quantity_on_hand
    assert after_stock == before_stock + 1


def test_warranty_claim_requires_registered_and_in_period_serial() -> None:
    with pytest.raises(ValidationError, match="not registered"):
        file_warranty_claim(serial_number="UNKNOWN-SN", issue_description="Motor noise")

    variant = make_variant()
    register_warranty(
        order_id=make_order().pk,
        variant_id=variant.pk,
        serial_number="SN-EXPIRED-1",
        customer_email="w@avnnexora.in",
        warranty_months=12,
        purchased_at=timezone.now() - timedelta(days=400),
    )
    with pytest.raises(ValidationError, match="expired"):
        file_warranty_claim(serial_number="SN-EXPIRED-1", issue_description="Heater fault")

    register_warranty(
        order_id=make_order().pk,
        variant_id=variant.pk,
        serial_number="SN-VALID-1",
        customer_email="w@avnnexora.in",
        warranty_months=12,
    )
    claim = file_warranty_claim(serial_number="SN-VALID-1", issue_description="Fan rattling")
    assert claim.status == "submitted"


def test_return_of_custom_quote_line_never_touches_stock(tmp_path, settings) -> None:
    """Quote/custom lines have no catalogue variant (NULL since F1, sentinel 0 before).

    A return for one must be accepted like before, but restocking must skip it rather than
    crash or invent stock for a variant that does not exist.
    """
    settings.MEDIA_ROOT = tmp_path
    order, _var, _wh = _setup_delivered_order("printer")
    OrderLine.objects.filter(order=order).update(variant_id=None, sku="QUOTE-Q-RET")
    levels_before = InventoryLevel.objects.count()

    ret = create_return_request(
        order_id=order.pk,
        items=[{"variant_id": None, "quantity": 1}],
        reason="defective",
    )
    approve_return_request(return_id=ret.pk)
    inspect_and_decide_return(
        return_id=ret.pk,
        decision="partial_refund",
        refund_amount_inr=Decimal("100.00"),
        restock_approved=True,
        notes="Custom part",
    )

    assert InventoryLevel.objects.count() == levels_before


@pytest.mark.parametrize("problem", ["no invoice", "credit note fails"])
def test_return_refund_without_credit_note_is_kept_and_flagged(tmp_path, settings, problem) -> None:
    """The money has moved: keep the refund and tell finance (L-35)."""
    settings.MEDIA_ROOT = tmp_path
    order, variant, _wh = _setup_delivered_order("printer")
    ret = create_return_request(
        order_id=order.pk, items=[{"variant_id": variant.pk, "quantity": 1}], reason="defective"
    )
    approve_return_request(return_id=ret.pk)
    patch = (
        mock.patch("invoices.services.get_invoice_id_for_order", return_value=None)
        if problem == "no invoice"
        else mock.patch("invoices.services.issue_credit_note", side_effect=ValidationError("x"))
    )
    with patch:
        decided = inspect_and_decide_return(
            return_id=ret.pk, decision="partial_refund", refund_amount_inr=Decimal("100.00")
        )
    assert decided.status == "refunded"
    assert Refund.objects.get(return_request=ret).amount_inr == Decimal("100.00")
    assert not CreditNote.objects.filter(order=order).exists()
    flag = ReconciliationMismatch.objects.get(payment__order=order, resolved=False)
    assert (flag.provider_status, flag.local_amount_paise) == ("credit_note_missing", 10000)
