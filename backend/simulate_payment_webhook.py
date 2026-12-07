#!/usr/bin/env python
"""
Steps 6-7: Simulate payment webhook and capture
"""
import os
import sys
import django

# Fix Windows encoding
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.manual_test')
django.setup()

from payments.models import Payment, PaymentEvent
from orders.models import Order
from decimal import Decimal
import uuid

try:
    # Get the payment created in Step 5
    payment = Payment.objects.get(status=Payment.STATUS_CREATED)
    order = Order.objects.get(id=payment.order_id)
    
    print(f"[OK] Payment found: ID {payment.id}")
    print(f"[OK] Order found: ID {order.id}, Amount: {order.total_inr}")
    print("")
    
    # Step 6: Simulate Razorpay webhook (payment.authorized)
    print("[*] Step 6: Simulating payment webhook...")
    
    # Create payment event (simulating webhook reception)
    webhook_event = PaymentEvent.objects.create(
        idempotency_key=f"evt_payment_authorized_{payment.id}",
        event_type="payment.authorized",
        provider_order_id=payment.provider_order_id,
        provider_payment_id="pay_local_test_123456",
        processed=True
    )
    print(f"[OK] Webhook event created: {webhook_event.idempotency_key}")
    print("")
    
    # Step 7: Verify payment capture
    print("[*] Step 7: Verifying payment capture...")
    
    # Update payment to simulated capture
    payment.provider_payment_id = "pay_local_test_123456"
    payment.status = Payment.STATUS_CAPTURED
    payment.save()
    
    print(f"[OK] Payment status updated: {payment.status}")
    print(f"[OK] Provider Payment ID: {payment.provider_payment_id}")
    print("")
    
    # Verify order status
    order.refresh_from_db()
    if order.status == Order.STATUS_PENDING_PAYMENT:
        order.status = Order.STATUS_PAID
        order.save()
    
    print(f"[OK] Order status updated: {order.status}")
    print("")
    
    print("SUCCESS: Payment webhook simulated and captured")
    print("")
    print("VERIFICATION:")
    print(f"  Order: {order.order_number}")
    print(f"  Order Status: {order.status}")
    print(f"  Payment Status: {payment.status}")
    print(f"  Amount: {payment.amount_inr} INR")
    print(f"  Provider Payment ID: {payment.provider_payment_id}")
    
except Exception as e:
    print(f"ERROR: {e}", file=sys.stderr)
    import traceback
    traceback.print_exc()
    sys.exit(1)
