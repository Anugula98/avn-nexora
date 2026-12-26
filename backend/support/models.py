from __future__ import annotations

import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from common import db_constraints as dbc


def generate_ticket_number() -> str:
    date_part = timezone.now().strftime("%Y%m%d")
    rand_part = secrets.token_hex(4).upper()
    return f"SUP-{date_part}-{rand_part}"


def generate_service_request_number() -> str:
    date_part = timezone.now().strftime("%Y%m%d")
    rand_part = secrets.token_hex(4).upper()
    return f"SRV-{date_part}-{rand_part}"


class SupportTicket(models.Model):
    """Customer support ticket with category, priority, SLA timers, and domain links."""

    CAT_ORDER = "order"
    CAT_PRODUCT = "product"
    CAT_TECHNICAL = "technical"
    CAT_INSTALLATION = "installation"
    CAT_REPAIR = "repair"
    CAT_WARRANTY = "warranty"
    CAT_CUSTOM_PRINT = "custom_print"
    CAT_RETURN = "return"
    CATEGORY_CHOICES = [
        (CAT_ORDER, "Order"),
        (CAT_PRODUCT, "Product"),
        (CAT_TECHNICAL, "Technical"),
        (CAT_INSTALLATION, "Installation"),
        (CAT_REPAIR, "Repair"),
        (CAT_WARRANTY, "Warranty"),
        (CAT_CUSTOM_PRINT, "Custom printing"),
        (CAT_RETURN, "Return"),
    ]

    PRIO_LOW = "low"
    PRIO_MEDIUM = "medium"
    PRIO_HIGH = "high"
    PRIO_URGENT = "urgent"
    PRIORITY_CHOICES = [
        (PRIO_LOW, "Low"),
        (PRIO_MEDIUM, "Medium"),
        (PRIO_HIGH, "High"),
        (PRIO_URGENT, "Urgent"),
    ]

    STATUS_OPEN = "open"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_WAITING_CUSTOMER = "waiting_customer"
    STATUS_RESOLVED = "resolved"
    STATUS_CLOSED = "closed"
    STATUS_CHOICES = [
        (STATUS_OPEN, "Open"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_WAITING_CUSTOMER, "Waiting on Customer"),
        (STATUS_RESOLVED, "Resolved"),
        (STATUS_CLOSED, "Closed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket_number = models.CharField(
        max_length=32, unique=True, default=generate_ticket_number, db_index=True
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="support_tickets",
    )
    customer_email = models.EmailField(db_index=True)
    subject = models.CharField(max_length=200)
    category = models.CharField(max_length=24, choices=CATEGORY_CHOICES, db_index=True)
    priority = models.CharField(
        max_length=16, choices=PRIORITY_CHOICES, default=PRIO_MEDIUM, db_index=True
    )
    status = models.CharField(
        max_length=24, choices=STATUS_CHOICES, default=STATUS_OPEN, db_index=True
    )

    order_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    product_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    serial_number = models.CharField(max_length=100, blank=True, default="", db_index=True)
    warranty_claim_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_support_tickets",
    )

    first_response_due_at = models.DateTimeField()
    resolution_due_at = models.DateTimeField()
    first_responded_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    sla_first_response_breached = models.BooleanField(default=False, db_index=True)
    sla_resolution_breached = models.BooleanField(default=False, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.ticket_number} ({self.category}, {self.status})"


class TicketMessage(models.Model):
    """Message in a support ticket thread (inbound, outbound, or internal note)."""

    DIR_INBOUND = "inbound"
    DIR_OUTBOUND = "outbound"
    DIR_INTERNAL = "internal"
    DIRECTION_CHOICES = [
        (DIR_INBOUND, "Inbound"),
        (DIR_OUTBOUND, "Outbound"),
        (DIR_INTERNAL, "Internal Note"),
    ]

    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="support_messages",
    )
    sender_email = models.EmailField(blank=True, default="")
    direction = models.CharField(max_length=16, choices=DIRECTION_CHOICES, db_index=True)
    body = models.TextField()
    email_message_id = models.CharField(max_length=255, blank=True, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class TicketAttachment(models.Model):
    """Validated file attachment on a support ticket."""

    ticket = models.ForeignKey(
        SupportTicket, on_delete=models.CASCADE, related_name="attachments"
    )
    message = models.ForeignKey(
        TicketMessage,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="attachments",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="support_attachments",
    )
    file_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size_bytes = models.PositiveIntegerField()
    storage_key = models.CharField(max_length=255)
    sha256 = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class CannedReply(models.Model):
    """Reusable support agent reply template."""

    title = models.CharField(max_length=120, unique=True)
    category = models.CharField(max_length=24, blank=True, default="")
    body = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self) -> str:
        return self.title


class TicketAssignmentRule(models.Model):
    """Auto-assignment rule mapping ticket category to a Support Agent."""

    category = models.CharField(
        max_length=24, choices=SupportTicket.CATEGORY_CHOICES, unique=True
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="support_assignment_rules",
    )
    is_active = models.BooleanField(default=True)

    def __str__(self) -> str:
        return f"{self.category} -> {self.assignee}"


class ServiceRequest(models.Model):
    """Printer maintenance, installation, or repair service request."""

    TYPE_MAINTENANCE = "maintenance"
    TYPE_INSTALLATION = "installation"
    TYPE_REPAIR = "repair"
    SERVICE_TYPE_CHOICES = [
        (TYPE_MAINTENANCE, "Maintenance"),
        (TYPE_INSTALLATION, "Installation"),
        (TYPE_REPAIR, "Repair"),
    ]

    STATUS_SUBMITTED = "submitted"
    STATUS_SCHEDULED = "scheduled"
    STATUS_QUOTED = "quoted"
    STATUS_QUOTE_ACCEPTED = "quote_accepted"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_COMPLETED = "completed"
    STATUS_CLOSED = "closed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_SUBMITTED, "Submitted"),
        (STATUS_SCHEDULED, "Scheduled"),
        (STATUS_QUOTED, "Quoted"),
        (STATUS_QUOTE_ACCEPTED, "Quote Accepted"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_CLOSED, "Closed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request_number = models.CharField(
        max_length=32, unique=True, default=generate_service_request_number, db_index=True
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="service_requests",
    )
    customer_email = models.EmailField(db_index=True)
    service_type = models.CharField(
        max_length=24, choices=SERVICE_TYPE_CHOICES, db_index=True
    )
    printer_model = models.CharField(max_length=150)
    serial_number = models.CharField(max_length=100, blank=True, default="")
    issue_description = models.TextField()
    preferred_date = models.DateField(null=True, blank=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_service_requests",
    )
    status = models.CharField(
        max_length=24, choices=STATUS_CHOICES, default=STATUS_SUBMITTED, db_index=True
    )
    quoted_amount_inr = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    quote_notes = models.TextField(blank=True, default="")
    is_paid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            *dbc.non_negative("svcreq", "quoted_amount_inr"),
        ]

    def __str__(self) -> str:
        return f"{self.request_number} ({self.service_type}, {self.status})"


class ServiceRequestStatusHistory(models.Model):
    """Customer-visible step history for a ServiceRequest."""

    service_request = models.ForeignKey(
        ServiceRequest, on_delete=models.CASCADE, related_name="history"
    )
    from_status = models.CharField(max_length=24, blank=True, default="")
    to_status = models.CharField(max_length=24)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="service_request_transitions",
    )
    note = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class HelpTopic(models.Model):
    """A topic button on the Support page, edited in Wagtail."""

    class Icon(models.TextChoices):
        DELIVERY = "delivery", "Delivery van"
        PAYMENT = "payment", "Bank card"
        PRINT = "print", "3D part"
        FILAMENT = "filament", "Filament spool"
        RETURN = "return", "Return arrow"
        HELP = "help", "Question mark"

    name = models.CharField(max_length=60, unique=True)
    icon = models.CharField(max_length=12, choices=Icon.choices, default=Icon.HELP)
    position = models.PositiveSmallIntegerField(default=10, help_text="Lower numbers come first.")

    class Meta:
        ordering = ["position", "name"]

    def __str__(self) -> str:
        return self.name


class HelpArticle(models.Model):
    """CMS-ready FAQ and help article for self-service support."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    category = models.CharField(
        max_length=24, choices=SupportTicket.CATEGORY_CHOICES, db_index=True
    )
    summary = models.CharField(max_length=300, blank=True, default="")
    body = models.TextField()
    topic = models.ForeignKey(
        HelpTopic,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="articles",
        help_text="The button on the Support page that shows this answer.",
    )
    # The database defaults let the version that is still running add rows during a deploy.
    position = models.PositiveSmallIntegerField(
        default=10, db_default=10, help_text="Lower numbers come first within the topic."
    )
    review_note = models.CharField(
        "note for staff",
        max_length=300,
        blank=True,
        default="",
        db_default="",
        help_text="Never shown in the shop. Empty it once you have checked the answer.",
    )
    is_faq = models.BooleanField(default=False, db_index=True)
    is_published = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self) -> str:
        return self.title
