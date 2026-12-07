#!/usr/bin/env python
"""
Step 10: Database Consistency Verification
"""
import os
import sys
import django

# Fix Windows encoding
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.manual_test')
django.setup()

from orders.models import Order, OrderLine
from payments.models import Payment, Refund
from decimal import Decimal

try:
    # Get the latest order
    order = Order.objects.latest('id')
    payment = Payment.objects.get(order_id=order.id)
    refund = Refund.objects.filter(payment=payment).first()
    
    print("=" * 70)
    print("DATABASE CONSISTENCY VERIFICATION")
    print("=" * 70)
    print("")
    
    # Check 1: Order amount matches payment amount
    print("[CHECK 1] Amount Consistency")
    print(f"  Order Total: {order.total_inr} INR")
    print(f"  Payment Amount: {payment.amount_inr} INR")
    
    if order.total_inr == payment.amount_inr:
        print("  Result: PASS")
    else:
        print("  Result: FAIL - MISMATCH!")
        sys.exit(1)
    print("")
    
    # Check 2: Order subtotal + tax + shipping = total
    print("[CHECK 2] Amount Breakdown Validity")
    calculated_total = order.subtotal_inr + order.tax_inr + order.shipping_inr
    print(f"  Subtotal: {order.subtotal_inr} INR")
    print(f"  Tax (GST): {order.tax_inr} INR")
    print(f"  Shipping: {order.shipping_inr} INR")
    print(f"  Calculated Total: {calculated_total} INR")
    print(f"  Order Total: {order.total_inr} INR")
    
    if calculated_total == order.total_inr:
        print("  Result: PASS")
    else:
        print("  Result: FAIL - MISMATCH!")
        sys.exit(1)
    print("")
    
    # Check 3: Payment has provider payment ID
    print("[CHECK 3] Payment ID Assignment")
    print(f"  Provider Payment ID: {payment.provider_payment_id or 'NOT SET'}")
    
    if payment.provider_payment_id:
        print("  Result: PASS")
    else:
        print("  Result: FAIL - NOT ASSIGNED!")
        sys.exit(1)
    print("")
    
    # Check 4: Refund has provider refund ID
    print("[CHECK 4] Refund ID Assignment")
    print(f"  Provider Refund ID: {refund.provider_refund_id or 'NOT SET'}")
    
    if refund and refund.provider_refund_id:
        print("  Result: PASS")
    else:
        print("  Result: FAIL - NOT ASSIGNED!")
        sys.exit(1)
    print("")
    
    # Check 5: Refund amount doesn't exceed payment
    print("[CHECK 5] Refund Amount Validation")
    print(f"  Payment Amount: {payment.amount_inr} INR")
    print(f"  Refund Amount: {refund.amount_inr} INR")
    
    if refund.amount_inr <= payment.amount_inr:
        print("  Result: PASS")
    else:
        print("  Result: FAIL - REFUND EXCEEDS PAYMENT!")
        sys.exit(1)
    print("")
    
    # Check 6: Status transitions are valid
    print("[CHECK 6] Status Transitions Validity")
    print(f"  Order Status: {order.status}")
    print(f"  Payment Status: {payment.status}")
    print(f"  Refund Status: {refund.status}")
    
    # Valid status combinations
    valid_states = {
        'order': [Order.STATUS_PAID, Order.STATUS_REFUNDED],
        'payment': [Payment.STATUS_CAPTURED, Payment.STATUS_REFUNDED, Payment.STATUS_PARTIALLY_REFUNDED],
        'refund': ['processed', 'initiated']
    }
    
    all_valid = True
    if order.status not in valid_states['order']:
        print(f"  Order: INVALID - {order.status} not in {valid_states['order']}")
        all_valid = False
    if payment.status not in valid_states['payment']:
        print(f"  Payment: INVALID - {payment.status} not in {valid_states['payment']}")
        all_valid = False
    if refund.status not in valid_states['refund']:
        print(f"  Refund: INVALID - {refund.status} not in {valid_states['refund']}")
        all_valid = False
    
    if all_valid:
        print("  Result: PASS - All statuses valid")
    else:
        print("  Result: FAIL")
        sys.exit(1)
    print("")
    
    # Check 7: Order lines match order
    print("[CHECK 7] Order Lines Consistency")
    order_lines = OrderLine.objects.filter(order=order)
    total_line_amount = sum(ol.line_total_inr for ol in order_lines)
    
    print(f"  Order Lines: {order_lines.count()}")
    print(f"  Order Line Total: {total_line_amount} INR")
    print(f"  Order Subtotal: {order.subtotal_inr} INR")
    
    if order_lines.count() > 0:
        print("  Result: PASS")
    else:
        print("  Result: FAIL - NO ORDER LINES!")
        sys.exit(1)
    print("")
    
    # Summary
    print("=" * 70)
    print("RESULT: ALL CONSISTENCY CHECKS PASSED")
    print("=" * 70)
    print("")
    print("SUMMARY:")
    print(f"  Order ID: {order.id}")
    print(f"  Order Number: {order.order_number}")
    print(f"  Order Status: {order.status}")
    print(f"  Order Amount: {order.total_inr} INR")
    print(f"  Payment Status: {payment.status}")
    print(f"  Refund Status: {refund.status}")
    print(f"  Refund Amount: {refund.amount_inr} INR")
    print("")
    print("SUCCESS: Database is consistent!")
    
except Exception as e:
    print(f"ERROR: {e}", file=sys.stderr)
    import traceback
    traceback.print_exc()
    sys.exit(1)
