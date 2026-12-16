from __future__ import annotations

import secrets
from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q

from common.db_constraints import non_negative
from tax.states import GST_STATES, state_key


def generate_session_token() -> str:
    return secrets.token_urlsafe(24)


class Seller(models.Model):
    """A legal entity that sells: its details go on invoices and decide the GST split.

    One seller today. Every order and invoice points at it, so a second legal entity can be added
    later without touching old records.
    """

    legal_name = models.CharField(max_length=200, default="AVN Nexora Manufacturing Pvt Ltd")
    trade_name = models.CharField(max_length=200, blank=True, default="")
    gstin = models.CharField(
        max_length=15,
        blank=True,
        default="29AABCA0000A1Z5",
        help_text="Leave empty while not registered for GST: the shop then charges no GST.",
    )
    pan = models.CharField(
        max_length=10,
        blank=True,
        default="",
        validators=[RegexValidator(r"^[A-Z]{5}[0-9]{4}[A-Z]$", "Enter a PAN such as ABCDE1234F.")],
    )
    state_name = models.CharField(max_length=100, default="Karnataka")
    state_code = models.CharField(
        max_length=4, default="29", help_text="Two-digit GST state code. Decides CGST/SGST or IGST."
    )
    address = models.TextField(default="Bengaluru, Karnataka, India")
    bank_details = models.TextField(
        blank=True, default="Bank details pending professional review"
    )
    invoice_prefix = models.CharField(
        max_length=20,
        unique=True,
        default="AVN-INV",
        help_text="Used from the next financial year: a year that has started keeps its series.",
    )
    credit_note_prefix = models.CharField(
        max_length=20, unique=True, default="AVN-CN", help_text="As for the invoice prefix."
    )
    invoice_footer = models.CharField(
        max_length=255,
        default="Subject to Bengaluru jurisdiction. Tax settings require professional validation.",
    )
    requires_professional_review = models.BooleanField(default=True)
    is_default = models.BooleanField(
        default=False, editable=False, help_text="The seller used for new orders."
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["is_default"], condition=Q(is_default=True), name="seller_one_default"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.legal_name} ({self.state_name})"

    def clean(self) -> None:
        """Refuse tax details that contradict each other."""
        errors = {}
        expected = GST_STATES.get(self.state_code)
        if expected is None:
            errors["state_code"] = "Unknown GST state code."
        elif state_key(self.state_name) != state_key(self.state_code):
            errors["state_code"] = f"State code {self.state_code} is {expected}."
        if self.gstin and not self.gstin.startswith(self.state_code):
            errors["gstin"] = "The GSTIN belongs to another state than the state code."
        elif self.gstin and self.pan and self.gstin[2:12] != self.pan:
            errors["pan"] = "The PAN does not match the one inside the GSTIN."
        if errors:
            raise ValidationError(errors)

    def save(self, *args: Any, **kwargs: Any) -> None:
        # There is always a default: the first seller becomes it, and the only one stays it.
        if not self.is_default:
            others = Seller.objects.filter(is_default=True).exclude(pk=self.pk)
            self.is_default = not others.exists()
        super().save(*args, **kwargs)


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
