from __future__ import annotations

from decimal import Decimal

from django.core.validators import RegexValidator
from django.db import models

from common.db_constraints import non_negative, positive


class Shipment(models.Model):
    STATUS_PENDING = "pending"
    STATUS_CREATED = "created"
    STATUS_IN_TRANSIT = "in_transit"
    STATUS_DELIVERED = "delivered"
    STATUS_FAILED = "failed"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_CREATED, "Created"),
        (STATUS_IN_TRANSIT, "In Transit"),
        (STATUS_DELIVERED, "Delivered"),
        (STATUS_FAILED, "Failed"),
    ]

    # One shipment per order (one-to-one); lines are allocated through ShipmentItem.
    order = models.OneToOneField("orders.Order", on_delete=models.PROTECT, related_name="+")
    awb_number = models.CharField(max_length=64, unique=True, null=True, blank=True)
    courier = models.CharField(max_length=80, blank=True, default="")
    courier_service = models.CharField(
        max_length=20,
        blank=True,
        default="",
        help_text="The service that booked the parcel (delhivery, shiprocket). Tracking asks it, "
        "also after the courier flags change.",
    )
    warehouse_id = models.PositiveBigIntegerField(default=1)
    weight_grams = models.PositiveIntegerField(default=1000)
    dimensions_cm = models.CharField(max_length=64, default="20x20x20")
    label_url = models.CharField(max_length=500, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    last_error = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class ShipmentItem(models.Model):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="items")
    order_line = models.ForeignKey("orders.OrderLine", on_delete=models.PROTECT, related_name="+")
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            *positive("shipitem", "quantity"),
            # Allocation table: an order line is allocated to at most one shipment row.
            models.UniqueConstraint(fields=["order_line"], name="shipitem_one_per_order_line"),
        ]


class TrackingEvent(models.Model):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="tracking_events")
    event_key = models.CharField(max_length=128, unique=True, db_index=True)
    courier_status = models.CharField(max_length=64)
    mapped_order_status = models.CharField(max_length=32, blank=True, default="")
    location = models.CharField(max_length=150, blank=True, default="")
    description = models.CharField(max_length=255, blank=True, default="")
    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["occurred_at", "id"]


class ShippingRate(models.Model):
    pin_prefix = models.CharField(max_length=6, unique=True)
    carrier = models.CharField(max_length=80, default="Flat Rate Surface")
    flat_rate_inr = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("149.00"))
    estimated_days = models.PositiveIntegerField(default=5)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [*non_negative("shiprate", "flat_rate_inr")]


class DeliveryArea(models.Model):
    """Where the shop delivers. While no area is active, the courier's own coverage decides."""

    pin_prefix = models.CharField(
        "PIN code or its first digits",
        max_length=6,
        unique=True,
        validators=[RegexValidator(r"^[1-9][0-9]{0,5}$", "Enter 1 to 6 digits.")],
        help_text="560034 is one PIN code, 560 is every PIN code that starts with 560.",
    )
    name = models.CharField(max_length=80, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["pin_prefix"]

    def __str__(self) -> str:
        return f"{self.pin_prefix} {self.name}".strip()


class DeliverySettings(models.Model):
    """The shop's own delivery rules. One record; without it nothing is free."""

    free_from_inr = models.DecimalField(
        "Free delivery from (₹)",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Products in the cart worth this much or more, with GST, are delivered free. "
        "The cart tells customers how much is missing. The value counts before any coupon. "
        "Empty: never free.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Delivery settings"
        verbose_name_plural = "Delivery settings"
        constraints = [*positive("deliveryset", "free_from_inr")]

    def __str__(self) -> str:
        return f"Free delivery from ₹{self.free_from_inr}" if self.free_from_inr else "Never free"
