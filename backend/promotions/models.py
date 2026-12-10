from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db import models
from django.db.models import F, Q

from common.db_constraints import non_negative


class Coupon(models.Model):
    TYPE_PERCENTAGE = "percentage"
    TYPE_FIXED = "fixed_amount"
    TYPE_FREE_SHIPPING = "free_shipping"

    DISCOUNT_TYPES = [
        (TYPE_PERCENTAGE, "Percentage"),
        (TYPE_FIXED, "Fixed Amount"),
        (TYPE_FREE_SHIPPING, "Free Shipping"),
    ]

    code = models.CharField(max_length=40, unique=True, db_index=True)
    discount_type = models.CharField(max_length=20, choices=DISCOUNT_TYPES)
    value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    min_cart_value_inr = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    excluded_category_slugs = models.JSONField(default=list, blank=True)
    excluded_brand_slugs = models.JSONField(default=list, blank=True)
    per_user_limit = models.PositiveIntegerField(default=1)
    total_limit = models.PositiveIntegerField(null=True, blank=True)
    times_redeemed = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            *non_negative("coupon", "value", "min_cart_value_inr"),
            models.CheckConstraint(
                condition=~Q(discount_type="percentage") | Q(value__lte=100),
                name="coupon_percentage_value_lte_100",
            ),
            models.CheckConstraint(
                condition=Q(valid_until__gte=F("valid_from")), name="coupon_valid_window"
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.code} ({self.discount_type})"


class CouponRedemption(models.Model):
    STATUS_ACTIVE = "active"
    STATUS_RELEASED = "released"

    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Active"),
        (STATUS_RELEASED, "Released"),
    ]

    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name="redemptions")
    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="+")
    user_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    customer_email = models.EmailField(blank=True, default="")
    discount_inr = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = [("coupon", "order")]
        constraints = [
            *non_negative("couponred", "discount_inr"),
            models.UniqueConstraint(
                fields=["order"],
                condition=Q(status="active"),
                name="couponred_one_active_per_order",
            ),
        ]
