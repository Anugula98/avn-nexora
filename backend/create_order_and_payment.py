#!/usr/bin/env python
"""
Steps 4-5: Create order and payment record for manual testing
"""
import os
import sys
import django
import uuid

# Fix Windows encoding
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.manual_test')
django.setup()

from orders.models import Order, OrderAddress, OrderLine
from payments.models import Payment
from catalog.models import ProductVariant
from django.contrib.auth import get_user_model
from decimal import Decimal

User = get_user_model()

try:
    # Get test customer and product
    customer = User.objects.get(email="test-payment@example.com")
    variant = ProductVariant.objects.get(sku="TEST-3D-PRINT-LOCAL-001")
    
    print(f"[OK] Customer found: {customer.email}")
    print(f"[OK] Product found: {variant.sku}, Price: {variant.price_inr}")
    print("")
    
    # Calculate totals
    item_price = Decimal("500.00")
    gst_rate = Decimal("18.00")
    gst_amount = (item_price * gst_rate / Decimal("100")).quantize(Decimal("0.00"))
    shipping = Decimal("100.00")
    total = item_price + gst_amount + shipping
    
    print("TEST ORDER DETAILS:")
    print(f"  Item: {variant.sku}")
    print(f"  Item Price: {item_price}")
    print(f"  GST ({gst_rate}%): {gst_amount}")
    print(f"  Shipping: {shipping}")
    print(f"  TOTAL: {total}")
    print("")
    
    # Step 4: Create order
    order = Order.objects.create(
        customer_email=customer.email,
        user_id=customer.id,
        status=Order.STATUS_PENDING_PAYMENT,
        subtotal_inr=item_price,
        tax_inr=gst_amount,
        shipping_inr=shipping,
        total_inr=total
    )
    print(f"[OK] Step 4: Order created")
    print(f"  Order ID: {order.id}")
    print(f"  Order Number: {order.order_number}")
    print(f"  Amount: {order.total_inr} INR")
    print(f"  Status: {order.status}")
    
    # Create order address
    address = OrderAddress.objects.create(
        order=order,
        recipient_name=customer.full_name or "Test Customer",
        phone=customer.phone,
        line1="123 Test Street",
        city="Bangalore",
        state="Karnataka",
        pin_code="560001"
    )
    print(f"  Address: {address.line1}, {address.city}, {address.state} {address.pin_code}")
    
    # Create order line
    order_line = OrderLine.objects.create(
        order=order,
        variant_id=variant.id,
        sku=variant.sku,
        name=variant.product.name,
        variant_title=variant.title,
        quantity=1,
        unit_price_inr=item_price,
        gst_rate=gst_rate,
        hsn_code=variant.hsn_code,
        line_total_inr=item_price
    )
    print(f"  Order Line: {order_line.quantity}x {variant.sku}")
    print("")
    
    # Step 5: Create payment record
    payment = Payment.objects.create(
        order_id=order.id,
        provider="razorpay",
        provider_order_id=f"order_{order.id}",
        amount_inr=order.total_inr,
        currency="INR",
        status=Payment.STATUS_CREATED
    )
    print(f"[OK] Step 5: Payment created")
    print(f"  Payment ID: {payment.id}")
    print(f"  Provider Order ID: {payment.provider_order_id}")
    print(f"  Amount: {payment.amount_inr} INR")
    print(f"  Status: {payment.status}")
    print("")
    
    print("SUCCESS: Order and Payment created for Part D Phase 2")
    print("")
    print("NEXT STEPS:")
    print(f"ORDER_ID={order.id}")
    print(f"PAYMENT_ID={payment.id}")
    print(f"CUSTOMER_EMAIL={customer.email}")
    print(f"TOTAL_AMOUNT={total}")
    
except Exception as e:
    print(f"ERROR: {e}", file=sys.stderr)
    import traceback
    traceback.print_exc()
    sys.exit(1)
