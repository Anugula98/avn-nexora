from __future__ import annotations

import secrets
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from common.db_constraints import non_negative, percent, positive


def generate_order_number() -> str:
    date_part = timezone.now().strftime("%Y%m%d")
    rand_part = secrets.token_hex(4).upper()
    return f"AVN-{date_part}-{rand_part}"


def generate_lookup_token() -> str:
    return secrets.token_urlsafe(24)


class SalesChannel(models.Model):
    """Where an order came from. A label only: no rule in the code depends on it."""

    WEBSITE = "website"

    class Type(models.TextChoices):
        WEB = "web", "Web"
        POS = "pos", "Point of sale"
        B2B = "b2b", "B2B"
        MARKETPLACE = "marketplace", "Marketplace"
        MANUAL = "manual", "Manual"

    code = models.SlugField(max_length=32, unique=True)
    name = models.CharField(max_length=100)
    type = models.CharField(max_length=16, choices=Type.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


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
    # Orders must outlive the buyer's account: deleting a user nulls the link and the
    # customer_name / customer_email snapshot below keeps the legal record readable.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    # Filled in by save() when not given: the default seller.
    seller = models.ForeignKey("checkout.Seller", on_delete=models.PROTECT, related_name="+")
    # Filled in by save() when not given: the website.
    channel = models.ForeignKey(SalesChannel, on_delete=models.PROTECT, related_name="+")
    customer_name = models.CharField(max_length=150, blank=True, default="")
    customer_email = models.EmailField(db_index=True)
    status = models.CharField(
        max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING_PAYMENT, db_index=True
    )
    subtotal_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    shipping_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    estimated_days = models.PositiveIntegerField(null=True, blank=True)
    expected_delivery_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["user", "-created_at"], name="ord_user_created_idx"),
            models.Index(fields=["status", "-created_at"], name="ord_status_created_idx"),
        ]
        constraints = [
            *non_negative(
                "ord", "subtotal_inr", "discount_inr", "tax_inr", "shipping_inr", "total_inr"
            ),
            # A coupon may also waive shipping, so the cap is subtotal + shipping.
            models.CheckConstraint(
                condition=Q(discount_inr__lte=F("subtotal_inr") + F("shipping_inr")),
                name="ord_discount_lte_subtotal_plus_shipping",
            ),
            models.CheckConstraint(
                condition=Q(
                    total_inr=F("subtotal_inr")
                    - F("discount_inr")
                    + F("tax_inr")
                    + F("shipping_inr")
                ),
                name="ord_total_matches_components",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.order_number} ({self.status})"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.seller_id is None:
            from checkout.sellers import get_default_seller

            self.seller = get_default_seller()
        if self.channel_id is None:
            from orders.services import get_default_channel

            self.channel = get_default_channel()
        super().save(*args, **kwargs)


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    # NULL for lines that do not come from the catalogue (custom-print quote orders).
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    sku = models.CharField(max_length=64)
    name = models.CharField(max_length=200)
    variant_title = models.CharField(max_length=150)
    personal_text = models.CharField(
        "customer's text",
        max_length=120,
        blank=True,
        default="",
        db_default="",  # the version before this one adds lines without it
        help_text="Print this on every piece of the line.",
    )
    quantity = models.PositiveIntegerField()
    unit_price_inr = models.DecimalField(max_digits=12, decimal_places=2)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2)
    hsn_code = models.CharField(max_length=16)
    line_total_inr = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["id"]
        constraints = [
            *positive("ordline", "quantity"),
            *non_negative("ordline", "unit_price_inr", "line_total_inr"),
            *percent("ordline", "gst_rate"),
            # Catalogue lines must be exact. Quote lines (no catalogue variant) store the
            # quoted subtotal and a unit price rounded to the paisa, so they may drift by
            # at most 1 paisa per unit.
            models.CheckConstraint(
                condition=(
                    Q(variant__isnull=False, line_total_inr=F("quantity") * F("unit_price_inr"))
                    | Q(
                        variant__isnull=True,
                        line_total_inr__gte=F("quantity") * (F("unit_price_inr") - Decimal("0.01")),
                        line_total_inr__lte=F("quantity") * (F("unit_price_inr") + Decimal("0.01")),
                    )
                ),
                name="ordline_line_total_matches_qty_x_unit",
            ),
        ]


class OrderAddress(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="shipping_address")
    recipient_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    line1 = models.CharField(max_length=255)
    line2 = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pin_code = models.CharField(max_length=6)


class OrderNote(models.Model):
    """What staff tell each other about an order. Never shown to the customer."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="notes")
    body = models.TextField(max_length=2000)
    author_email = models.EmailField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return self.body[:80]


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
