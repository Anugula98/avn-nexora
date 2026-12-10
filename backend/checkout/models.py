from __future__ import annotations

import secrets
from decimal import Decimal

from django.db import models
from django.db.models import F, Q

from common.db_constraints import non_negative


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
    confirmed_order = models.ForeignKey(
        "orders.Order", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            *non_negative(
                "chk",
                "subtotal_inr",
                "discount_inr",
                "cgst_inr",
                "sgst_inr",
                "igst_inr",
                "tax_inr",
                "shipping_inr",
                "total_inr",
            ),
            models.CheckConstraint(
                condition=Q(tax_inr=F("cgst_inr") + F("sgst_inr") + F("igst_inr")),
                name="chk_tax_equals_gst_split",
            ),
            models.CheckConstraint(
                condition=Q(
                    total_inr=F("subtotal_inr")
                    - F("discount_inr")
                    + F("tax_inr")
                    + F("shipping_inr")
                ),
                name="chk_total_matches_components",
            ),
        ]
