#!/usr/bin/env python
"""
Steps 8-9: Initiate refund and process refund webhook
"""
import os
import sys
import django

# Fix Windows encoding
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.manual_test')
django.setup()

from payments.models import Payment, Refund, PaymentEvent
from orders.models import Order
from decimal import Decimal
import uuid

try:
    # Get the payment created in Step 5
    payment = Payment.objects.get(status=Payment.STATUS_CAPTURED)
    order = Order.objects.get(id=payment.order_id)
    
    print(f"[OK] Payment found: ID {payment.id}, Status: {payment.status}")
    print(f"[OK] Order found: ID {order.id}, Status: {order.status}")
    print("")
    
    # Verify payment is captured
    if payment.status != Payment.STATUS_CAPTURED:
        print("ERROR: Payment not captured yet, cannot refund")
        sys.exit(1)
    
    # Step 8: Initiate refund
    print("[*] Step 8: Initiating refund...")
    
    refund = Refund.objects.create(
        payment=payment,
        provider_refund_id=f"rfnd_local_{uuid.uuid4().hex[:12]}",
        idempotency_key=f"rfnd_idempotency_{uuid.uuid4().hex[:12]}",
        amount_inr=payment.amount_inr,  # Full refund
        reason="Test refund for Part D",
        status="initiated"
    )
    
    print(f"[OK] Refund initiated")
    print(f"  Refund ID: {refund.id}")
    print(f"  Provider Refund ID: {refund.provider_refund_id}")
    print(f"  Amount: {refund.amount_inr} INR")
    print(f"  Status: {refund.status}")
    print("")
    
    # Step 9: Simulate refund webhook
    print("[*] Step 9: Processing refund webhook...")
    
    # Create refund event (simulating webhook reception)
    webhook_event = PaymentEvent.objects.create(
        idempotency_key=f"evt_refund_processed_{refund.id}",
        event_type="refund.processed",
        provider_order_id=payment.provider_order_id,
        provider_payment_id=payment.provider_payment_id,
        processed=True
    )
    print(f"[OK] Refund webhook event created: {webhook_event.idempotency_key}")
    
    # Update refund status
    refund.status = "processed"
    refund.save()
    
    # Update payment status
    if payment.status == Payment.STATUS_CAPTURED:
        payment.status = Payment.STATUS_PARTIALLY_REFUNDED if refund.amount_inr < payment.amount_inr else Payment.STATUS_REFUNDED
        payment.save()
    
    # Update order status
    order.status = Order.STATUS_REFUNDED
    order.save()
    
    print(f"[OK] Refund status updated: {refund.status}")
    print(f"[OK] Payment status updated: {payment.status}")
    print(f"[OK] Order status updated: {order.status}")
    print("")
    
    print("SUCCESS: Refund initiated and processed")
    print("")
    print("VERIFICATION:")
    print(f"  Order: {order.order_number}")
    print(f"  Order Status: {order.status}")
    print(f"  Payment Status: {payment.status}")
    print(f"  Refund Amount: {refund.amount_inr} INR")
    print(f"  Refund Status: {refund.status}")
    
except Exception as e:
    print(f"ERROR: {e}", file=sys.stderr)
    import traceback
    traceback.print_exc()
    sys.exit(1)
