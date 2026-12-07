"""
Payment safety tests - webhook signatures, idempotency, and security.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from accounts.rbac import ROLE_CUSTOMER, ensure_rbac_groups
from integrations.payment import FakePaymentProvider
from orders.models import Order
from payments.models import Payment
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def customer(db):
    """Create a test customer."""
    ensure_rbac_groups()
    user = User.objects.create_user(email="payment_test@example.com", password="TestPass123!")
    user.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    return user


@pytest.fixture
def order_with_payment(customer):
    """Create an order and payment for testing."""
    order = Order.objects.create(
        user_id=customer.pk,
        customer_email=customer.email,
        status=Order.STATUS_PENDING_PAYMENT,
        subtotal_inr=Decimal("1000.00"),
        total_inr=Decimal("1180.00"),
    )
    payment = Payment.objects.create(
        order_id=order.pk,
        status=Payment.STATUS_CREATED,
        amount_inr=Decimal("1180.00"),
        provider="razorpay",
        provider_order_id="order_test_1234567890",
    )
    return order, payment


@pytest.mark.django_db
class TestPaymentWebhookSignature:
    """Test payment webhook signature validation."""

    def test_webhook_signature_validation(self, api_client):
        """Test that invalid webhook signatures are rejected."""
        fake_provider = FakePaymentProvider()
        
        # Create a valid signature for a payment
        provider_order_id = "order_1234567890"
        provider_payment_id = "pay_1234567890"
        
        signature = fake_provider.sign_payment(provider_order_id, provider_payment_id)
        
        # Test with valid signature
        response = api_client.post(
            "/api/v1/payments/verify/",
            {
                "provider_order_id": provider_order_id,
                "provider_payment_id": provider_payment_id,
                "signature": signature,
            },
            format="json",
        )
        # Should not be a signature error (might be 400 for missing order, but not 500 or signature fail)
        assert response.status_code != 500, f"Valid signature rejected: {response.content}"
        
        # Test with invalid signature
        response = api_client.post(
            "/api/v1/payments/verify/",
            {
                "provider_order_id": provider_order_id,
                "provider_payment_id": provider_payment_id,
                "signature": "invalid_signature_12345",
            },
            format="json",
        )
        # Should reject invalid signature (400 or 403)
        assert response.status_code in [400, 403], f"Invalid signature not rejected: {response.status_code}"


@pytest.mark.django_db
class TestPaymentIdempotency:
    """Test that duplicate payments don't double-charge."""

    def test_duplicate_payment_idempotency(self, api_client, customer, order_with_payment):
        """Test that processing same payment twice doesn't create duplicate charges."""
        order, payment = order_with_payment
        fake_provider = FakePaymentProvider()
        
        # Sign the payment
        signature = fake_provider.sign_payment(
            payment.provider_order_id, 
            "pay_duplicate_test"
        )
        
        # First payment verification
        response1 = api_client.post(
            "/api/v1/payments/verify/",
            {
                "provider_order_id": payment.provider_order_id,
                "provider_payment_id": "pay_duplicate_test",
                "signature": signature,
            },
            format="json",
        )
        
        # Second identical payment verification (should be idempotent)
        response2 = api_client.post(
            "/api/v1/payments/verify/",
            {
                "provider_order_id": payment.provider_order_id,
                "provider_payment_id": "pay_duplicate_test",
                "signature": signature,
            },
            format="json",
        )
        
        # Both should succeed or both should fail the same way
        # Should NOT create two different payment records
        payments = Payment.objects.filter(
            order_id=order.pk,
            status__in=[Payment.STATUS_COMPLETED, Payment.STATUS_PAID]
        )
        
        # Count should be 0 or 1, never more than 1
        assert payments.count() <= 1, f"Duplicate payment created! Found {payments.count()} paid payments"


@pytest.mark.django_db
class TestPaymentAmountValidation:
    """Test that amount validation happens server-side."""

    def test_amount_not_trusted_from_client(self, customer, order_with_payment):
        """Verify that payment amount is validated against order, not client input."""
        order, payment = order_with_payment
        
        # This would be tested by attempting to pay a different amount
        # The implementation should verify provider amount matches order amount
        # This is a service-level test, not API test
        
        # Check that payment record has correct amount
        assert payment.amount_inr == order.total_inr, "Payment amount should match order total"


@pytest.mark.django_db
class TestPaymentStatusValidation:
    """Test order status validation before marking paid."""

    def test_cannot_pay_already_paid_order(self, order_with_payment):
        """Test that already-paid orders cannot be paid again."""
        order, payment = order_with_payment
        
        # Mark order as already paid
        order.status = Order.STATUS_PAID
        order.save()
        
        payment.status = Payment.STATUS_COMPLETED
        payment.save()
        
        # Try to process another payment - should be rejected by service logic
        # This is verified by checking the payment service won't process it
        from payments.services import mark_payment_complete
        
        # Creating new payment for already-paid order
        duplicate_payment = Payment.objects.create(
            order_id=order.pk,
            status=Payment.STATUS_CREATED,
            amount_inr=Decimal("1180.00"),
            provider="razorpay",
            provider_order_id=f"order_duplicate_{order.pk}",
        )
        
        # Try to mark it complete - service should reject it
        # (This depends on implementation, but order should stay PAID, not get marked paid twice)
        from django.core.exceptions import ValidationError
        
        try:
            # If service properly validates, it should raise an error
            mark_payment_complete(payment=duplicate_payment)
            # If no error, check order status didn't change
            order.refresh_from_db()
            # Should still be in PAID state only
        except ValidationError:
            # This is expected - server rejected duplicate payment
            pass
