from __future__ import annotations

from django.db import models


class EmailTemplate(models.Model):
    EVENT_ORDER_PLACED = "order_placed"
    EVENT_ORDER_PAID = "order_paid"
    EVENT_ORDER_SHIPPED = "order_shipped"
    EVENT_ORDER_DELIVERED = "order_delivered"
    EVENT_RETURN_APPROVED = "return_approved"
    EVENT_REFUND_ISSUED = "refund_issued"
    EVENT_INVOICE_READY = "invoice_ready"

    EVENT_CHOICES = [
        (EVENT_ORDER_PLACED, "Order Placed"),
        (EVENT_ORDER_PAID, "Order Paid"),
        (EVENT_ORDER_SHIPPED, "Order Shipped"),
        (EVENT_ORDER_DELIVERED, "Order Delivered"),
        (EVENT_RETURN_APPROVED, "Return Approved"),
        (EVENT_REFUND_ISSUED, "Refund Issued"),
        (EVENT_INVOICE_READY, "Invoice Ready"),
    ]

    event_key = models.CharField(max_length=40, unique=True, choices=EVENT_CHOICES)
    subject_template = models.CharField(max_length=200)
    body_template = models.TextField()
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.event_key


class NotificationLog(models.Model):
    CHANNEL_EMAIL = "email"
    CHANNEL_SMS = "sms"

    STATUS_QUEUED = "queued"
    STATUS_SENT = "sent"
    STATUS_FAILED = "failed"
    STATUS_SKIPPED = "skipped"

    channel = models.CharField(max_length=16, default=CHANNEL_EMAIL)
    event_key = models.CharField(max_length=40, db_index=True)
    recipient = models.CharField(max_length=255)
    subject = models.CharField(max_length=200, blank=True, default="")
    body = models.TextField(blank=True, default="")
    status = models.CharField(max_length=16, default=STATUS_SENT)
    error_message = models.CharField(max_length=255, blank=True, default="")
    # Order emails are saved with their details before they are sent, so that one which could not
    # be queued or sent is tried again (notifications.tasks.send_unsent_emails_task).
    context = models.JSONField(null=True, blank=True, editable=False)
    attempts = models.PositiveSmallIntegerField(default=0, editable=False)
    last_attempt_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
