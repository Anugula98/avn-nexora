from __future__ import annotations

import secrets
from decimal import Decimal

from django.db import models


def generate_session_token() -> str:
    return secrets.token_urlsafe(24)


class SellerSettings(models.Model):
    """Admin-editable seller tax & GST registration details (requires professional validation)."""

    legal_name = models.CharField(max_length=200, default="AVN Nexora Manufacturing Pvt Ltd")
    gstin = models.CharField(max_length=15, blank=True, default="29AABCA0000A1Z5")
    state_name = models.CharField(max_length=100, default="Karnataka")
    state_code = models.CharField(max_length=4, default="29")
    address = models.TextField(default="Bengaluru, Karnataka, India")
    bank_details = models.TextField(
        blank=True, default="Bank details pending professional review"
    )
    invoice_footer = models.CharField(
        max_length=255,
        default="Subject to Bengaluru jurisdiction. Tax settings require professional validation.",
    )
    requires_professional_review = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.legal_name} ({self.state_name})"


class CheckoutSession(models.Model):
    STATUS_OPEN = "open"
    STATUS_CONFIRMED = "confirmed"

    STATUS_CHOICES = [
        (STATUS_OPEN, "Open"),
        (STATUS_CONFIRMED, "Confirmed"),
    ]

    session_token = models.CharField(
        max_length=64, unique=True, default=generate_session_token, db_index=True
    )
    cart_id = models.PositiveBigIntegerField(db_index=True)
    user_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    customer_email = models.EmailField()
    address_json = models.JSONField(default=dict)
    pin_code = models.CharField(max_length=6)
    coupon_code = models.CharField(max_length=40, blank=True, default="")
    subtotal_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    cgst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    sgst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    igst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    shipping_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    estimated_days = models.PositiveIntegerField(default=5)
    price_snapshot = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_OPEN)
    confirmed_order_id = models.PositiveBigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
