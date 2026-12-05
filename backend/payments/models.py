from __future__ import annotations

from django.db import models


class Payment(models.Model):
    STATUS_CREATED = "created"
    STATUS_CAPTURED = "captured"
    STATUS_FAILED = "failed"
    STATUS_PARTIALLY_REFUNDED = "partially_refunded"
    STATUS_REFUNDED = "refunded"

    STATUS_CHOICES = [
        (STATUS_CREATED, "Created"),
        (STATUS_CAPTURED, "Captured"),
        (STATUS_FAILED, "Failed"),
        (STATUS_PARTIALLY_REFUNDED, "Partially Refunded"),
        (STATUS_REFUNDED, "Refunded"),
    ]

    order_id = models.PositiveBigIntegerField(db_index=True)
    provider = models.CharField(max_length=32, default="fake")
    provider_order_id = models.CharField(max_length=128, unique=True, db_index=True)
    provider_payment_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    amount_inr = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=8, default="INR")
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default=STATUS_CREATED)
    raw_response_ref = models.CharField(max_length=128, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class PaymentEvent(models.Model):
    idempotency_key = models.CharField(max_length=128, unique=True, db_index=True)
    event_type = models.CharField(max_length=64)
    provider_order_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    provider_payment_id = models.CharField(max_length=128, blank=True, default="")
    processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Refund(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="refunds")
    provider_refund_id = models.CharField(max_length=128, unique=True)
    idempotency_key = models.CharField(max_length=128, unique=True)
    amount_inr = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=32, default="processed")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ReconciliationMismatch(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="mismatches")
    local_status = models.CharField(max_length=32)
    provider_status = models.CharField(max_length=32)
    local_amount_paise = models.PositiveBigIntegerField()
    provider_amount_paise = models.PositiveBigIntegerField()
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
