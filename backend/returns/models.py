from __future__ import annotations

from decimal import Decimal

from django.db import models


class ReturnPolicySettings(models.Model):
    """Admin-editable return policy settings (requires legal review before launch)."""

    return_window_days = models.PositiveIntegerField(default=7)
    eligible_product_types = models.JSONField(
        default=list,
        help_text=(
            "Product types eligible for return, e.g. printer, scanner, accessory, spare_part"
        ),
    )
    allowed_reasons = models.JSONField(default=list)
    requires_legal_review = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)


class ReturnRequest(models.Model):
    STATUS_REQUESTED = "requested"
    STATUS_APPROVED = "approved"
    STATUS_RECEIVED = "received"
    STATUS_INSPECTED = "inspected"
    STATUS_REFUNDED = "refunded"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_REQUESTED, "Requested"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_RECEIVED, "Received"),
        (STATUS_INSPECTED, "Inspected"),
        (STATUS_REFUNDED, "Refunded"),
        (STATUS_REJECTED, "Rejected"),
    ]

    order_id = models.PositiveBigIntegerField(db_index=True)
    user_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    customer_email = models.EmailField()
    items_json = models.JSONField(default=list)
    reason = models.CharField(max_length=255)
    photo_urls = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_REQUESTED)
    return_awb = models.CharField(max_length=64, blank=True, default="")
    restock_approved = models.BooleanField(default=False)
    refund_amount_inr = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    decision_notes = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class WarrantyRegistration(models.Model):
    user_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    customer_email = models.EmailField()
    order_id = models.PositiveBigIntegerField(db_index=True)
    variant_id = models.PositiveBigIntegerField(db_index=True)
    serial_number = models.CharField(max_length=100, unique=True, db_index=True)
    warranty_months = models.PositiveIntegerField(default=12)
    purchased_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class WarrantyClaim(models.Model):
    STATUS_SUBMITTED = "submitted"
    STATUS_UNDER_REVIEW = "under_review"
    STATUS_APPROVED = "approved"
    STATUS_RESOLVED = "resolved"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_SUBMITTED, "Submitted"),
        (STATUS_UNDER_REVIEW, "Under Review"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_RESOLVED, "Resolved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    registration = models.ForeignKey(
        WarrantyRegistration, on_delete=models.CASCADE, related_name="claims"
    )
    issue_description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_SUBMITTED)
    support_ticket_id = models.PositiveBigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
