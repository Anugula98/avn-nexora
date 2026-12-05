from __future__ import annotations

import secrets
from decimal import Decimal

from django.db import models
from django.utils import timezone


def generate_order_number() -> str:
    date_part = timezone.now().strftime("%Y%m%d")
    rand_part = secrets.token_hex(4).upper()
    return f"AVN-{date_part}-{rand_part}"


def generate_lookup_token() -> str:
    return secrets.token_urlsafe(24)


class Order(models.Model):
    STATUS_PENDING_PAYMENT = "pending_payment"
    STATUS_PAID = "paid"
    STATUS_PROCESSING = "processing"
    STATUS_SHIPPED = "shipped"
    STATUS_DELIVERED = "delivered"
    STATUS_CANCELLED = "cancelled"
    STATUS_RETURN_REQUESTED = "return_requested"
    STATUS_RETURNED = "returned"
    STATUS_REFUNDED = "refunded"

    STATUS_CHOICES = [
        (STATUS_PENDING_PAYMENT, "Pending Payment"),
        (STATUS_PAID, "Paid"),
        (STATUS_PROCESSING, "Processing"),
        (STATUS_SHIPPED, "Shipped"),
        (STATUS_DELIVERED, "Delivered"),
        (STATUS_CANCELLED, "Cancelled"),
        (STATUS_RETURN_REQUESTED, "Return Requested"),
        (STATUS_RETURNED, "Returned"),
        (STATUS_REFUNDED, "Refunded"),
    ]

    order_number = models.CharField(
        max_length=32, unique=True, default=generate_order_number, db_index=True
    )
    lookup_token = models.CharField(
        max_length=64, unique=True, default=generate_lookup_token, db_index=True
    )
    user_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    customer_email = models.EmailField(db_index=True)
    status = models.CharField(
        max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING_PAYMENT, db_index=True
    )
    subtotal_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    shipping_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["user_id", "-created_at"], name="ord_user_created_idx"),
            models.Index(fields=["status", "-created_at"], name="ord_status_created_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.order_number} ({self.status})"


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    variant_id = models.PositiveBigIntegerField(db_index=True)
    sku = models.CharField(max_length=64)
    name = models.CharField(max_length=200)
    variant_title = models.CharField(max_length=150)
    quantity = models.PositiveIntegerField()
    unit_price_inr = models.DecimalField(max_digits=12, decimal_places=2)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2)
    hsn_code = models.CharField(max_length=16)
    line_total_inr = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["id"]


class OrderAddress(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="shipping_address")
    recipient_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    line1 = models.CharField(max_length=255)
    line2 = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pin_code = models.CharField(max_length=6)


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="status_history")
    from_status = models.CharField(max_length=32, blank=True, default="")
    to_status = models.CharField(max_length=32)
    actor_id = models.PositiveBigIntegerField(null=True, blank=True)
    actor_email = models.EmailField(blank=True, default="")
    reason = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
