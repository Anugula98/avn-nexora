"""F1 acceptance: PostgreSQL itself rejects bad money, orphans and duplicates.

Every test writes directly through the ORM (no service-layer validation) so the only thing
that can reject the row is the database. Foreign keys are DEFERRABLE INITIALLY DEFERRED in
Django's PostgreSQL schema, so orphan tests switch constraints to IMMEDIATE first; in
production the same orphan fails at COMMIT instead.
"""

from __future__ import annotations

import threading
import uuid
from decimal import Decimal

import pytest
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from catalog.models import Brand, Category, Product, ProductVariant
from inventory.models import InventoryLevel, Warehouse
from invoices.models import CreditNote, Invoice
from orders.models import Order, OrderLine
from payments.models import Payment, Refund
from printing.models import DesignRevision, PersonalisedOrder, PersonalisedProductType
from promotions.models import Coupon, CouponRedemption
from returns.models import ReturnRequest
from shipping.models import Shipment, ShipmentItem

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(
        connection.vendor != "postgresql", reason="Database-level guarantees need PostgreSQL"
    ),
]

D = Decimal


def _immediate() -> None:
    with connection.cursor() as cur:
        cur.execute("SET CONSTRAINTS ALL IMMEDIATE")


def _rejected(fn) -> IntegrityError:  # type: ignore[no-untyped-def]
    with pytest.raises(IntegrityError) as exc, transaction.atomic():
        _immediate()
        fn()
    return exc.value


def _order(total: str = "118.00") -> Order:
    return Order.objects.create(
        customer_email="f1@demo.avnnexora.invalid",
        subtotal_inr=D("100.00"),
        tax_inr=D(total) - D("100.00"),
        total_inr=D(total),
    )


def _variant() -> ProductVariant:
    tag = uuid.uuid4().hex[:8]
    brand = Brand.objects.create(name=f"B{tag}", slug=f"b-{tag}")
    cat = Category.objects.create(name=f"C{tag}", slug=f"c-{tag}")
    prod = Product.objects.create(name=f"P{tag}", slug=f"p-{tag}", brand=brand, category=cat)
    return ProductVariant.objects.create(
        product=prod, sku=f"SKU-{tag}", title="Std", price_inr=D("100.00")
    )


def _payment(order: Order, amount: str = "118.00") -> Payment:
    return Payment.objects.create(
        order=order,
        provider_order_id=f"po_{uuid.uuid4().hex}",
        amount_inr=D(amount),
        status=Payment.STATUS_CAPTURED,
    )


def _invoice(order: Order, total: str = "118.00") -> Invoice:
    return Invoice.objects.create(
        invoice_number=f"INV-{uuid.uuid4().hex[:10]}",
        financial_year="2026-27",
        order=order,
        customer_email=order.customer_email,
        place_of_supply="Karnataka",
        subtotal_inr=D("100.00"),
        cgst_inr=D(total) - D("100.00"),
        tax_inr=D(total) - D("100.00"),
        total_inr=D(total),
        total_in_words="x",
    )


# --- acceptance list ------------------------------------------------------------------


def test_negative_price_rejected() -> None:
    v = _variant()
    exc = _rejected(lambda: ProductVariant.objects.filter(pk=v.pk).update(price_inr=D("-1")))
    assert "variant_price_inr_gte0" in str(exc)


def test_negative_refund_rejected() -> None:
    pay = _payment(_order())
    exc = _rejected(
        lambda: Refund.objects.create(
            payment=pay, provider_refund_id="r-neg", idempotency_key="k-neg", amount_inr=D("-5")
        )
    )
    assert "refund_amount_inr_gt0" in str(exc)


def test_refund_above_amount_paid_rejected_by_trigger() -> None:
    pay = _payment(_order(), "118.00")
    Refund.objects.create(
        payment=pay, provider_refund_id="r-1", idempotency_key="k-1", amount_inr=D("100.00")
    )
    exc = _rejected(
        lambda: Refund.objects.create(
            payment=pay, provider_refund_id="r-2", idempotency_key="k-2", amount_inr=D("18.01")
        )
    )
    assert "refund_total_lte_paid" in str(exc) or "exceeds amount paid" in str(exc)
    # Exactly the remaining amount is still accepted.
    Refund.objects.create(
        payment=pay, provider_refund_id="r-3", idempotency_key="k-3", amount_inr=D("18.00")
    )


def test_orphan_payment_rejected() -> None:
    exc = _rejected(
        lambda: Payment.objects.create(
            order_id=987654321, provider_order_id="po_orphan", amount_inr=D("1.00")
        )
    )
    assert "foreign key" in str(exc).lower()


def test_orphan_invoice_rejected() -> None:
    order = _order()
    inv_kwargs = {
        "invoice_number": "INV-ORPHAN",
        "financial_year": "2026-27",
        "order_id": order.pk + 10_000_000,
        "customer_email": "x@demo.avnnexora.invalid",
        "place_of_supply": "Karnataka",
        "subtotal_inr": D("1.00"),
        "total_inr": D("1.00"),
        "total_in_words": "one",
    }
    exc = _rejected(lambda: Invoice.objects.create(**inv_kwargs))
    assert "foreign key" in str(exc).lower()


def test_duplicate_invoice_for_one_order_rejected() -> None:
    order = _order()
    _invoice(order)
    exc = _rejected(lambda: _invoice(order))
    assert "order_id" in str(exc)


# --- further money rules ---------------------------------------------------------------


def test_sale_price_above_price_rejected() -> None:
    v = _variant()
    _rejected(lambda: ProductVariant.objects.filter(pk=v.pk).update(sale_price_inr=D("100.01")))


def test_order_total_must_match_components() -> None:
    _rejected(
        lambda: Order.objects.create(
            customer_email="x@demo.avnnexora.invalid",
            subtotal_inr=D("100"),
            tax_inr=D("18"),
            total_inr=D("100"),
        )
    )


def test_line_total_must_equal_quantity_times_unit_price() -> None:
    order, v = _order(), _variant()
    line = {
        "order": order,
        "variant": v,
        "sku": v.sku,
        "name": "n",
        "variant_title": "t",
        "quantity": 2,
        "unit_price_inr": D("50.00"),
        "gst_rate": D("18"),
        "hsn_code": "8477",
    }
    _rejected(lambda: OrderLine.objects.create(**line, line_total_inr=D("90.00")))
    OrderLine.objects.create(**line, line_total_inr=D("100.00"))


def test_gst_rate_outside_0_100_rejected() -> None:
    v = _variant()
    _rejected(lambda: ProductVariant.objects.filter(pk=v.pk).update(gst_rate=D("101")))


def test_invoice_tax_must_equal_gst_split() -> None:
    order = _order()
    _rejected(
        lambda: Invoice.objects.create(
            invoice_number="INV-SPLIT",
            financial_year="2026-27",
            order=order,
            customer_email=order.customer_email,
            place_of_supply="Karnataka",
            subtotal_inr=D("100"),
            cgst_inr=D("9"),
            sgst_inr=D("8"),
            tax_inr=D("18"),
            total_inr=D("118"),
            total_in_words="x",
        )
    )


def test_credit_notes_cannot_exceed_invoice_total() -> None:
    order = _order()
    inv = _invoice(order, "118.00")
    kw = {"invoice": inv, "order": order, "financial_year": "2026-27", "reason": "r"}
    CreditNote.objects.create(credit_note_number="CN-1", amount_inr=D("100"), **kw)
    exc = _rejected(
        lambda: CreditNote.objects.create(credit_note_number="CN-2", amount_inr=D("19"), **kw)
    )
    assert "creditnote_total_lte_invoice" in str(exc) or "exceeds invoice total" in str(exc)


# --- uniqueness ------------------------------------------------------------------------


def test_one_shipment_item_per_order_line() -> None:
    order, v = _order(), _variant()
    line = OrderLine.objects.create(
        order=order,
        variant=v,
        sku=v.sku,
        name="n",
        variant_title="t",
        quantity=1,
        unit_price_inr=D("100"),
        gst_rate=D("18"),
        hsn_code="8477",
        line_total_inr=D("100"),
    )
    shipment = Shipment.objects.create(order=order)
    ShipmentItem.objects.create(shipment=shipment, order_line=line, quantity=1)
    _rejected(lambda: ShipmentItem.objects.create(shipment=shipment, order_line=line, quantity=1))
    _rejected(lambda: Shipment.objects.create(order=order))


def test_one_refund_per_return_request_and_per_idempotency_key() -> None:
    order = _order()
    pay = _payment(order)
    ret = ReturnRequest.objects.create(order=order, customer_email="r@x.invalid", reason="r")
    Refund.objects.create(
        payment=pay,
        return_request=ret,
        provider_refund_id="rr-1",
        idempotency_key="rk-1",
        amount_inr=D("1"),
    )
    _rejected(
        lambda: Refund.objects.create(
            payment=pay,
            return_request=ret,
            provider_refund_id="rr-2",
            idempotency_key="rk-2",
            amount_inr=D("1"),
        )
    )
    _rejected(
        lambda: Refund.objects.create(
            payment=pay, provider_refund_id="rr-3", idempotency_key="rk-1", amount_inr=D("1")
        )
    )


def test_one_active_coupon_redemption_per_order() -> None:
    order = _order()
    now = timezone.now()
    c1, c2 = (
        Coupon.objects.create(
            code=f"F1{i}",
            discount_type=Coupon.TYPE_FIXED,
            value=D("10"),
            valid_from=now,
            valid_until=now,
        )
        for i in (1, 2)
    )
    CouponRedemption.objects.create(coupon=c1, order=order, discount_inr=D("10"))
    _rejected(lambda: CouponRedemption.objects.create(coupon=c2, order=order, discount_inr=D("5")))
    CouponRedemption.objects.create(
        coupon=c2,
        order=order,
        discount_inr=D("5"),
        status=CouponRedemption.STATUS_RELEASED,
    )


def test_one_design_revision_number_per_personalised_order(django_user_model) -> None:
    user = django_user_model.objects.create_user(email="d@x.invalid", password="x")
    ptype = PersonalisedProductType.objects.create(code="f1-mug", name="Mug")
    porder = PersonalisedOrder.objects.create(customer=user, product_type=ptype)
    DesignRevision.objects.create(personalised_order=porder, revision_number=1, action="upload")
    _rejected(
        lambda: DesignRevision.objects.create(
            personalised_order=porder, revision_number=1, action="approve"
        )
    )


def test_inventory_level_cannot_reserve_more_than_on_hand_or_duplicate_row() -> None:
    wh = Warehouse.objects.create(
        name="F1", code=f"F1-{uuid.uuid4().hex[:6]}", city="B", state="K", pin_code="560001"
    )
    InventoryLevel.objects.create(variant_id=1, warehouse=wh, quantity_on_hand=2)
    _rejected(
        lambda: InventoryLevel.objects.filter(variant_id=1, warehouse=wh).update(
            quantity_reserved=3
        )
    )
    _rejected(lambda: InventoryLevel.objects.create(variant_id=1, warehouse=wh))


# --- concurrency: refund idempotency (defect found in F1) -------------------------------


@pytest.mark.django_db(transaction=True)
def test_concurrent_refunds_with_same_key_reach_provider_once() -> None:
    from integrations.payment import FakePaymentProvider, ProviderRefund
    from payments.services import issue_refund

    order = _order("118.00")
    pay = _payment(order, "118.00")
    Payment.objects.filter(pk=pay.pk).update(provider_payment_id="pay_f1")
    calls: list[int] = []
    barrier = threading.Barrier(2)

    class SlowProvider(FakePaymentProvider):
        # refund() returns id and status since L-29; the race under test is unchanged.
        def refund(
            self, provider_payment_id: str, amount_paise: int, *, idempotency_key: str
        ) -> ProviderRefund:
            calls.append(amount_paise)
            threading.Event().wait(0.3)  # widen the race window
            return ProviderRefund(f"rf_{uuid.uuid4().hex}", status="processed")

    results: list[object] = []

    def worker() -> None:
        try:
            barrier.wait()
            results.append(
                issue_refund(
                    order_id=order.pk,
                    amount_inr=D("10.00"),
                    idempotency_key="same-key",
                    provider=SlowProvider(),
                )
            )
        except Exception as exc:  # noqa: BLE001 - recorded for the assertion
            results.append(exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(calls) == 1, f"provider refunded {len(calls)} times: {results}"
    assert Refund.objects.filter(idempotency_key="same-key").count() == 1
