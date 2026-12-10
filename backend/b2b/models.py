from __future__ import annotations

import secrets
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from common import db_constraints as dbc


def generate_rfq_number() -> str:
    date_part = timezone.now().strftime("%Y%m%d")
    rand_part = secrets.token_hex(4).upper()
    return f"RFQ-{date_part}-{rand_part}"


class Organisation(models.Model):
    """B2B customer organisation with format-validated GSTIN and staff verification."""

    STATUS_PENDING = "pending_verification"
    STATUS_VERIFIED = "verified"
    STATUS_REJECTED = "rejected"
    STATUS_SUSPENDED = "suspended"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending Verification"),
        (STATUS_VERIFIED, "Verified"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_SUSPENDED, "Suspended"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    legal_name = models.CharField(max_length=200)
    gstin = models.CharField(max_length=15, unique=True, db_index=True)
    address_line1 = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pin_code = models.CharField(max_length=6)
    status = models.CharField(
        max_length=24,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_organisations",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    credit_terms_enabled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.legal_name} ({self.gstin})"


class OrganisationMembership(models.Model):
    """User membership within a B2B Organisation."""

    ROLE_BUYER = "buyer"
    ROLE_APPROVER = "approver"
    ROLE_ADMIN = "admin"
    ROLE_CHOICES = [
        (ROLE_BUYER, "Buyer"),
        (ROLE_APPROVER, "Approver"),
        (ROLE_ADMIN, "Admin"),
    ]

    organisation = models.ForeignKey(
        Organisation,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="b2b_memberships",
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_BUYER)
    spending_limit_inr = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("organisation", "user")]
        ordering = ["created_at"]
        constraints = [
            *dbc.non_negative("orgmember", "spending_limit_inr"),
        ]

    def __str__(self) -> str:
        return f"{self.user} @ {self.organisation.legal_name} ({self.role})"


class BulkPriceTier(models.Model):
    """Global quantity-based bulk unit price tier for a catalog ProductVariant."""

    variant_id = models.PositiveBigIntegerField(db_index=True)
    min_quantity = models.PositiveIntegerField()
    unit_price_inr = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("variant_id", "min_quantity")]
        ordering = ["variant_id", "min_quantity"]
        constraints = [
            *dbc.non_negative("bulktier", "unit_price_inr"),
        ]


class OrganisationPriceListItem(models.Model):
    """Organisation-specific negotiated unit price for a ProductVariant."""

    organisation = models.ForeignKey(
        Organisation,
        on_delete=models.CASCADE,
        related_name="price_list_items",
    )
    variant_id = models.PositiveBigIntegerField(db_index=True)
    min_quantity = models.PositiveIntegerField(default=1)
    negotiated_unit_price_inr = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("organisation", "variant_id", "min_quantity")]
        ordering = ["variant_id", "min_quantity"]
        constraints = [
            *dbc.non_negative("orgpli", "negotiated_unit_price_inr"),
        ]


class RequestForQuote(models.Model):
    """B2B Request for Quote (RFQ) submitted by a verified organisation."""

    STATUS_SUBMITTED = "submitted"
    STATUS_QUOTED = "quoted"
    STATUS_ACCEPTED = "accepted"
    STATUS_REJECTED = "rejected"
    STATUS_EXPIRED = "expired"
    STATUS_CHOICES = [
        (STATUS_SUBMITTED, "Submitted"),
        (STATUS_QUOTED, "Quoted"),
        (STATUS_ACCEPTED, "Accepted"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_EXPIRED, "Expired"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    rfq_number = models.CharField(
        max_length=32, unique=True, default=generate_rfq_number, db_index=True
    )
    organisation = models.ForeignKey(
        Organisation,
        on_delete=models.CASCADE,
        related_name="rfqs",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_rfqs",
    )
    title = models.CharField(max_length=200)
    notes = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=24, choices=STATUS_CHOICES, default=STATUS_SUBMITTED, db_index=True
    )
    quoted_total_inr = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    valid_until = models.DateTimeField(null=True, blank=True)
    quoted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="quoted_rfqs",
    )
    quoted_at = models.DateTimeField(null=True, blank=True)
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="accepted_rfqs",
    )
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            *dbc.non_negative("rfq", "quoted_total_inr"),
        ]

    def __str__(self) -> str:
        return f"{self.rfq_number} ({self.status})"


class RFQLineItem(models.Model):
    """Line item within an RFQ (catalog variant or custom specification)."""

    rfq = models.ForeignKey(RequestForQuote, on_delete=models.CASCADE, related_name="lines")
    variant_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    description = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField()
    target_unit_price_inr = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    quoted_unit_price_inr = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["id"]
        constraints = [
            *dbc.non_negative("rfqline", "target_unit_price_inr", "quoted_unit_price_inr"),
        ]


class PurchaseOrder(models.Model):
    """B2B Purchase Order with internal approval workflow and Order conversion."""

    STATUS_PENDING_APPROVAL = "pending_approval"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CONVERTED = "converted_to_order"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_PENDING_APPROVAL, "Pending Approval"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_CONVERTED, "Converted to Order"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    TERMS_PREPAID = "prepaid"
    TERMS_NET_15 = "net_15"
    TERMS_NET_30 = "net_30"
    TERMS_NET_45 = "net_45"
    PAYMENT_TERMS_CHOICES = [
        (TERMS_PREPAID, "Prepaid"),
        (TERMS_NET_15, "Net 15"),
        (TERMS_NET_30, "Net 30"),
        (TERMS_NET_45, "Net 45"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey(
        Organisation,
        on_delete=models.CASCADE,
        related_name="purchase_orders",
    )
    po_number = models.CharField(max_length=64, db_index=True)
    rfq = models.ForeignKey(
        RequestForQuote,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="purchase_orders",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_purchase_orders",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_purchase_orders",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="rejected_purchase_orders",
    )
    rejection_reason = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(
        max_length=24, choices=STATUS_CHOICES, default=STATUS_PENDING_APPROVAL, db_index=True
    )
    payment_terms = models.CharField(
        max_length=16, choices=PAYMENT_TERMS_CHOICES, default=TERMS_NET_30
    )
    total_inr = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    order = models.ForeignKey(
        "orders.Order", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    document_name = models.CharField(max_length=255, blank=True, default="")
    document_key = models.CharField(max_length=255, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("organisation", "po_number")]
        ordering = ["-created_at"]
        constraints = [
            *dbc.non_negative("b2bpo", "total_inr"),
        ]

    def __str__(self) -> str:
        return f"{self.po_number} @ {self.organisation.legal_name} ({self.status})"


class PurchaseOrderLineItem(models.Model):
    """Line item within a PurchaseOrder."""

    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="lines"
    )
    variant_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    description = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField()
    unit_price_inr = models.DecimalField(max_digits=12, decimal_places=2)
    line_total_inr = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["id"]
        constraints = [
            *dbc.positive("b2bpoline", "quantity"),
            *dbc.non_negative("b2bpoline", "unit_price_inr", "line_total_inr"),
            models.CheckConstraint(
                condition=models.Q(
                    line_total_inr=models.F("quantity") * models.F("unit_price_inr")
                ),
                name="b2bpoline_line_total_matches_qty_x_unit",
            ),
        ]


class RFQAttachment(models.Model):
    """File attachment reference on a RequestForQuote."""

    rfq = models.ForeignKey(RequestForQuote, on_delete=models.CASCADE, related_name="attachments")
    file_name = models.CharField(max_length=255)
    storage_key = models.CharField(max_length=255)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="rfq_attachments",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class RFQMessage(models.Model):
    """Negotiation thread message on a RequestForQuote."""

    rfq = models.ForeignKey(RequestForQuote, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="rfq_messages",
    )
    is_staff = models.BooleanField(default=False)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class EnterpriseEnquiry(models.Model):
    """Enterprise lead enquiry for manufacturing, training, or bulk supply."""

    TYPE_MANUFACTURING = "manufacturing"
    TYPE_TRAINING = "training"
    TYPE_BULK_SUPPLY = "bulk_supply"
    TYPE_GENERAL = "general"
    TYPE_CHOICES = [
        (TYPE_MANUFACTURING, "Manufacturing"),
        (TYPE_TRAINING, "Training"),
        (TYPE_BULK_SUPPLY, "Bulk Supply"),
        (TYPE_GENERAL, "General"),
    ]

    STATUS_NEW = "new"
    STATUS_ASSIGNED = "assigned"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_CLOSED = "closed"
    STATUS_CHOICES = [
        (STATUS_NEW, "New"),
        (STATUS_ASSIGNED, "Assigned"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_CLOSED, "Closed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_name = models.CharField(max_length=200)
    contact_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True, default="")
    enquiry_type = models.CharField(
        max_length=24, choices=TYPE_CHOICES, default=TYPE_MANUFACTURING
    )
    message = models.TextField()
    status = models.CharField(
        max_length=24, choices=STATUS_CHOICES, default=STATUS_NEW, db_index=True
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_enquiries",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.company_name} ({self.status})"
