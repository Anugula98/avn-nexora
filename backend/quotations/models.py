from __future__ import annotations

import secrets
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from common import db_constraints as dbc


def generate_quote_number() -> str:
    today = timezone.localdate().strftime("%Y%m%d")
    token = secrets.token_hex(3).upper()
    return f"Q-{today}-{token}"


class QuotationSettings(models.Model):
    """Singleton settings for quotation expiry and SLA thresholds."""

    default_expiry_hours = models.PositiveIntegerField(default=168)
    review_sla_hours = models.PositiveIntegerField(default=24)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get_solo(cls) -> QuotationSettings:
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class QuoteRequest(models.Model):
    """Custom 3D printing quotation request with state-machine lifecycle."""

    STATUS_SUBMITTED = "submitted"
    STATUS_UNDER_REVIEW = "under_review"
    STATUS_QUOTED = "quoted"
    STATUS_REVISION_REQUESTED = "revision_requested"
    STATUS_ACCEPTED = "accepted"
    STATUS_EXPIRED = "expired"
    STATUS_REJECTED = "rejected"
    STATUS_PAID = "paid"
    STATUS_CHOICES = [
        (STATUS_SUBMITTED, "Submitted"),
        (STATUS_UNDER_REVIEW, "Under Review"),
        (STATUS_QUOTED, "Quoted"),
        (STATUS_REVISION_REQUESTED, "Revision Requested"),
        (STATUS_ACCEPTED, "Accepted"),
        (STATUS_EXPIRED, "Expired"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_PAID, "Paid"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    quote_number = models.CharField(
        max_length=32,
        unique=True,
        default=generate_quote_number,
        db_index=True,
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quote_requests",
    )
    customer_email = models.EmailField(db_index=True)
    configuration_id = models.UUIDField(db_index=True)
    model_file_id = models.UUIDField(db_index=True)
    status = models.CharField(
        max_length=24,
        choices=STATUS_CHOICES,
        default=STATUS_SUBMITTED,
        db_index=True,
    )
    pricing_version = models.PositiveIntegerField(default=1)
    auto_estimate_snapshot = models.JSONField(default=dict, blank=True)

    final_subtotal_inr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    gst_rate_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("18.00"),
    )
    gst_amount_inr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    shipping_inr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    final_total_inr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )

    staff_notes = models.TextField(blank=True)
    customer_notes = models.TextField(blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    order = models.ForeignKey(
        "orders.Order", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            *dbc.non_negative(
                "quote",
                "final_subtotal_inr",
                "gst_amount_inr",
                "shipping_inr",
                "final_total_inr",
            ),
            *dbc.percent("quote", "gst_rate_percent"),
        ]

    def __str__(self) -> str:
        return f"{self.quote_number} ({self.status})"


class QuoteStatusHistory(models.Model):
    """Audit trail of status changes for a QuoteRequest."""

    quote = models.ForeignKey(
        QuoteRequest,
        on_delete=models.CASCADE,
        related_name="status_history",
    )
    from_status = models.CharField(max_length=24, blank=True)
    to_status = models.CharField(max_length=24)
    actor_id = models.PositiveBigIntegerField(null=True, blank=True)
    actor_email = models.EmailField(blank=True)
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
