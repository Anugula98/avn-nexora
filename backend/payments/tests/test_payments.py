import hashlib
import hmac
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from catalog.models import Brand, Category, Product, ProductVariant
from integrations.payment import (
    FakePaymentProvider,
    ProviderPaymentStatus,
    RazorpayPaymentProvider,
)
from inventory.models import InventoryLevel, Warehouse
from inventory.services import adjust_stock, commit_reservation
from orders.models import Order, OrderLine, OrderStatusHistory
from payments.models import Payment, ReconciliationMismatch
from payments.services import (
    expire_unpaid_orders,
    initiate_payment,
    reconcile_payments,
)

pytestmark = pytest.mark.django_db(transaction=True)


def _create_pending_order(amount: Decimal = Decimal("1500.00")) -> Order:
    return Order.objects.create(
        customer_email="pay@avnnexora.in", subtotal_inr=amount, total_inr=amount
    )


def test_tampered_signature_rejected_and_order_stays_unpaid() -> None:
    order = _create_pending_order()
    payment = initiate_payment(order=order)
    client = APIClient()

    res = client.post(
        "/api/v1/payments/verify/",
        {
            "provider_order_id": payment.provider_order_id,
            "provider_payment_id": "pay_fake_001",
            "signature": "tampered_bad_signature",
        },
        format="json",
    )
    assert res.status_code == 400
    order.refresh_from_db()
    assert order.status == Order.STATUS_PENDING_PAYMENT


def test_same_webhook_sent_5_times_changes_order_once() -> None:
    order = _create_pending_order()
    payment = initiate_payment(order=order)
    prov = FakePaymentProvider()

    body_bytes = json.dumps(
        {
            "event": "payment.captured",
            "event_id": f"evt_{payment.provider_order_id}",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_wh_001",
                        "order_id": payment.provider_order_id,
                    }
                }
            },
        }
    ).encode("utf-8")
    sig = hmac.new(prov.secret.encode(), body_bytes, hashlib.sha256).hexdigest()

    def send_once(_: int) -> int:
        try:
            client = APIClient()
            r = client.post(
                "/api/v1/payments/webhook/",
                data=body_bytes,
                content_type="application/json",
                HTTP_X_RAZORPAY_SIGNATURE=sig,
            )
            return r.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=5) as pool:
        statuses = list(pool.map(send_once, range(5)))

    assert all(s == 200 for s in statuses)
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert OrderStatusHistory.objects.filter(order=order, to_status=Order.STATUS_PAID).count() == 1


def test_client_verify_racing_webhook_results_in_single_paid_transition() -> None:
    order = _create_pending_order()
    payment = initiate_payment(order=order)
    prov = FakePaymentProvider()
    pay_id = "pay_race_001"
    client_sig = prov.sign_payment(payment.provider_order_id, pay_id)

    body_bytes = json.dumps(
        {
            "event": "payment.captured",
            "event_id": f"evt_race_{payment.provider_order_id}",
            "payload": {
                "payment": {"entity": {"id": pay_id, "order_id": payment.provider_order_id}}
            },
        }
    ).encode("utf-8")
    wh_sig = hmac.new(prov.secret.encode(), body_bytes, hashlib.sha256).hexdigest()

    def do_verify() -> int:
        try:
            return (
                APIClient()
                .post(
                    "/api/v1/payments/verify/",
                    {
                        "provider_order_id": payment.provider_order_id,
                        "provider_payment_id": pay_id,
                        "signature": client_sig,
                    },
                    format="json",
                )
                .status_code
            )
        finally:
            connections.close_all()

    def do_webhook() -> int:
        try:
            return (
                APIClient()
                .post(
                    "/api/v1/payments/webhook/",
                    data=body_bytes,
                    content_type="application/json",
                    HTTP_X_RAZORPAY_SIGNATURE=wh_sig,
                )
                .status_code
            )
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(do_verify)
        f2 = pool.submit(do_webhook)
        assert f1.result() == 200
        assert f2.result() == 200

    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert OrderStatusHistory.objects.filter(order=order, to_status=Order.STATUS_PAID).count() == 1


def test_failed_payment_retry_and_unpaid_order_expiry() -> None:
    brand = Brand.objects.create(name="ExpB", slug="exp-b")
    cat = Category.objects.create(name="ExpC", slug="exp-c")
    prod = Product.objects.create(
        name="ExpP", slug="exp-p", product_type="filament", brand=brand, category=cat
    )
    var = ProductVariant.objects.create(
        product=prod, sku="EXP-1", title="Std", price_inr=Decimal("1000.00")
    )
    wh = Warehouse.objects.create(
        name="WH", code="EXP-WH", city="BLR", state="KA", pin_code="560001"
    )
    adjust_stock(variant_id=var.pk, warehouse=wh, quantity_delta=5)

    order = Order.objects.create(
        customer_email="exp@avnnexora.in",
        subtotal_inr=Decimal("1000.00"),
        total_inr=Decimal("1000.00"),
    )
    OrderLine.objects.create(
        order=order,
        variant_id=var.pk,
        sku=var.sku,
        name=prod.name,
        variant_title=var.title,
        quantity=2,
        unit_price_inr=Decimal("1000.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="3916",
        line_total_inr=Decimal("2000.00"),
    )
    commit_reservation(  # as checkout does
        owner_key="test", variant_id=var.pk, quantity=2, reference_id=order.order_number
    )
    level = InventoryLevel.objects.get(variant_id=var.pk, warehouse=wh)
    assert level.quantity_on_hand == 3

    p1 = initiate_payment(order=order)
    Payment.objects.filter(pk=p1.pk).update(status=Payment.STATUS_FAILED)
    p2 = initiate_payment(order=order)
    assert p2.pk != p1.pk

    # Expire stale unpaid order -> cancels and restores stock
    Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(minutes=60))
    expired_count = expire_unpaid_orders(expiry_minutes=30)
    assert expired_count == 1
    order.refresh_from_db()
    assert order.status == Order.STATUS_CANCELLED
    level.refresh_from_db()
    assert level.quantity_on_hand == 5


def test_reconciliation_detects_mismatched_payment() -> None:
    order = _create_pending_order(Decimal("2000.00"))
    payment = Payment.objects.create(
        order_id=order.pk,
        provider="fakepaymentprovider",
        provider_order_id="ord_rec_1",
        provider_payment_id="pay_rec_1",
        amount_inr=Decimal("2000.00"),
        status=Payment.STATUS_CAPTURED,
    )
    fake = FakePaymentProvider()
    fake.payments["pay_rec_1"] = ProviderPaymentStatus(
        provider_payment_id="pay_rec_1",
        status="refunded",
        amount_paise=200000,
    )
    found = reconcile_payments(provider=fake)
    assert found == 1
    assert ReconciliationMismatch.objects.filter(
        payment=payment, provider_status="refunded"
    ).exists()


# Opt-in sandbox call. It used to read RAZORPAY_KEY_ID/SECRET, which the test and CI settings
# remove from the environment so ordinary runs never reach Razorpay; so it could never run (F4).
# Separate variable names keep it opt-in: integrations/tests/test_razorpay_sandbox.py.
@pytest.mark.skipif(
    not (
        os.environ.get("RAZORPAY_SANDBOX_KEY_ID") and os.environ.get("RAZORPAY_SANDBOX_KEY_SECRET")
    ),
    reason="Razorpay sandbox keys not set (RAZORPAY_SANDBOX_KEY_ID / RAZORPAY_SANDBOX_KEY_SECRET).",
)
def test_razorpay_test_mode_order_creation() -> None:
    prov = RazorpayPaymentProvider(
        key_id=os.environ["RAZORPAY_SANDBOX_KEY_ID"],
        key_secret=os.environ["RAZORPAY_SANDBOX_KEY_SECRET"],
    )
    res = prov.create_order(amount_paise=10000, currency="INR", receipt="test_rcpt")
    assert res.provider_order_id.startswith("order_")
