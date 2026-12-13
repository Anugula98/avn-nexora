"""Seed clearly-marked DEMO transactional data for migration testing.

Creates (via public services where possible, fake payment provider only):
  * demo catalogue (seed_demo_catalog) + stock
  * DEMO order A: paid, invoiced, partially refunded with credit note, shipped
  * DEMO order B: pending payment
  * DEMO order C: from a custom-print quote (variant-less order line)
  * one coupon redemption

Run from backend/:  python scripts/seed_transactional_demo.py
Every e-mail used ends in @demo.avnnexora.invalid so the rows are easy to find and purge.
This script never talks to a live provider: it forces the fake payment provider.
"""

from __future__ import annotations

import os
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.ci")
for _k in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET"):
    os.environ.pop(_k, None)

import django  # noqa: E402

django.setup()

from django.core.management import call_command  # noqa: E402
from django.utils import timezone  # noqa: E402

from catalog.models import ProductVariant  # noqa: E402
from checkout.models import SellerSettings  # noqa: E402
from inventory.models import Warehouse  # noqa: E402
from inventory.services import adjust_stock  # noqa: E402
from invoices.services import issue_credit_note, issue_invoice_for_order  # noqa: E402
from orders.models import Order, OrderAddress, OrderLine  # noqa: E402
from orders.services import create_order_from_quote, transition  # noqa: E402
from payments.services import initiate_payment, issue_refund, mark_payment_captured  # noqa: E402
from promotions.models import Coupon, CouponRedemption  # noqa: E402

DEMO = "@demo.avnnexora.invalid"
ADDR = {
    "recipient_name": "Demo Buyer",
    "phone": "9999999999",
    "line1": "1 Demo Street",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pin_code": "560001",
}


def _order(variant: ProductVariant, qty: int, email: str) -> Order:
    sub = variant.price_inr * qty
    tax = (sub * Decimal("0.18")).quantize(Decimal("0.01"))
    order = Order.objects.create(
        customer_email=email, subtotal_inr=sub, tax_inr=tax, total_inr=sub + tax
    )
    OrderAddress.objects.create(order=order, **ADDR)
    OrderLine.objects.create(
        order=order,
        variant_id=variant.pk,
        sku=variant.sku,
        name=variant.product.name,
        variant_title=variant.title,
        quantity=qty,
        unit_price_inr=variant.price_inr,
        gst_rate=Decimal("18.00"),
        hsn_code="8477",
        line_total_inr=sub,
    )
    return order


def main() -> None:
    from django.conf import settings  # noqa: PLC0415

    if os.environ.get("AVN_ALLOW_DEMO_SEED") != "1":
        raise SystemExit("Refusing to seed: set AVN_ALLOW_DEMO_SEED=1 for a throwaway database.")
    # seed_demo_catalog refuses DEBUG=False; this script is opt-in for throwaway databases only.
    settings.DEBUG = True
    if Order.objects.filter(customer_email__endswith=DEMO).exists():
        print("Demo transactional data already present; nothing to do.")
        return
    call_command("seed_demo_catalog")
    SellerSettings.objects.get_or_create(defaults={"state_name": "Karnataka"})
    wh = Warehouse.objects.filter(is_active=True).first() or Warehouse.objects.create(
        name="Demo WH", code="DEMO-WH", city="Bengaluru", state="Karnataka", pin_code="560001"
    )
    variants = list(ProductVariant.objects.select_related("product").order_by("pk")[:3])
    for v in variants:
        adjust_stock(variant_id=v.pk, warehouse=wh, quantity_delta=10, reason="DEMO seed")

    # Order A: paid -> invoiced -> shipped -> partial refund + credit note
    a = _order(variants[0], 2, f"buyer-a{DEMO}")
    pay = initiate_payment(order=a)
    mark_payment_captured(provider_order_id=pay.provider_order_id, provider_payment_id="pay_demo_a")
    inv = issue_invoice_for_order(order_id=a.pk)
    transition(a.pk, Order.STATUS_PROCESSING)
    from shipping.services import create_shipment_for_order  # noqa: PLC0415

    try:
        create_shipment_for_order(order_id=a.pk)
    except Exception as exc:  # noqa: BLE001 - demo seed tolerates provider errors
        print(f"Shipment not created for demo order A: {exc}")
    issue_refund(order_id=a.pk, amount_inr=Decimal("100.00"), idempotency_key="demo-refund-a")
    issue_credit_note(invoice_id=inv.pk, amount_inr=Decimal("100.00"), reason="DEMO partial refund")

    # Order B: pending payment
    _order(variants[1], 1, f"buyer-b{DEMO}")

    # Order C: custom print quote order (line has no catalogue variant)
    create_order_from_quote(
        user_id=None,  # type: ignore[arg-type]
        customer_email=f"buyer-c{DEMO}",
        address_data=ADDR,
        quote_number="DEMO-Q-1",
        item_name="DEMO custom print",
        variant_title="PLA / Black",
        quantity=3,
        subtotal_inr=Decimal("1000.00"),
        gst_rate=Decimal("18.00"),
        tax_inr=Decimal("180.00"),
        shipping_inr=Decimal("0.00"),
        total_inr=Decimal("1180.00"),
    )

    coupon, _ = Coupon.objects.get_or_create(
        code="DEMO10",
        defaults={
            "discount_type": Coupon.TYPE_PERCENTAGE,
            "value": Decimal("10.00"),
            "valid_from": timezone.now(),
            "valid_until": timezone.now() + timedelta(days=30),
        },
    )
    CouponRedemption.objects.create(
        coupon=coupon, order_id=a.pk, customer_email=a.customer_email, discount_inr=Decimal("0.00")
    )
    print(
        "Seeded demo transactional data:",
        Order.objects.filter(customer_email__endswith=DEMO).count(),
        "orders",
    )


if __name__ == "__main__":
    main()
