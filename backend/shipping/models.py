from __future__ import annotations

from decimal import Decimal

from django.db import models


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

    order_id = models.PositiveBigIntegerField(unique=True, db_index=True)
    awb_number = models.CharField(max_length=64, unique=True, null=True, blank=True)
    courier = models.CharField(max_length=80, blank=True, default="")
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
    order_line_id = models.PositiveBigIntegerField()
    quantity = models.PositiveIntegerField(default=1)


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
