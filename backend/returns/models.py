from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models

from common.db_constraints import non_negative


class ReturnPolicySettings(models.Model):
    """Admin-editable return policy settings (requires legal review before launch)."""

    return_window_days = models.PositiveIntegerField(default=7)
    eligible_product_types = models.JSONField(
        default=list,
        help_text=(
            "Product types a customer can ask to return: printer, scanner, accessory, spare_part, "
            "filament, resin, printed_product. Check seal and condition before you approve."
        ),
    )
    allowed_reasons = models.JSONField(default=list)
    warranty_shipping_inr = models.DecimalField(
        "warranty shipping charge (INR)",
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="What the customer pays for shipping per warranty claim. 0: the shop pays.",
    )
    requires_legal_review = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [*non_negative("returnpolicy", "warranty_shipping_inr")]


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

    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="+")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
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
        constraints = [*non_negative("ret", "refund_amount_inr")]


class ReturnPhoto(models.Model):
    """A customer's photo of the returned item. The file is in private storage."""

    return_request = models.ForeignKey(
        ReturnRequest, on_delete=models.CASCADE, related_name="photos"
    )
    storage_key = models.CharField(max_length=255, unique=True)
    file_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size_bytes = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return self.file_name


class WarrantyRegistration(models.Model):
    user_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    customer_email = models.EmailField()
    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="+")
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, related_name="+"
    )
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
    # Its tickets point here (SupportTicket.warranty_claim_id); the claim keeps no ticket id.
    shipping_charge_inr = models.DecimalField(
        "shipping charge (INR)",
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="The charge that applied when the customer made the claim.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
