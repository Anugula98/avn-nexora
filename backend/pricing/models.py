from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models


class PricingConfigVersion(models.Model):
    """Immutable, versioned rate configuration for custom 3D printing quotes."""

    version = models.PositiveIntegerField(unique=True)
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.CharField(max_length=255, blank=True)

    machine_rate_per_hour_inr = models.DecimalField(max_digits=10, decimal_places=2)
    electricity_rate_per_hour_inr = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    depreciation_rate_per_hour_inr = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    labour_per_unit_inr = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    packaging_per_unit_inr = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    wastage_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("10.00"),
    )
    markup_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("30.00"),
    )
    minimum_charge_inr = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("100.00"),
    )
    gst_rate_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("18.00"),
    )
    default_throughput_cm3_per_hour = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("12.00"),
    )
    infill_shell_factor = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=Decimal("0.2500"),
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="pricing_versions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version"]

    def __str__(self) -> str:
        return f"Pricing v{self.version} ({'active' if self.is_active else 'archived'})"


class MaterialRate(models.Model):
    """Material density and INR-per-gram rate for a specific PricingConfigVersion."""

    pricing_version = models.ForeignKey(
        PricingConfigVersion,
        on_delete=models.CASCADE,
        related_name="material_rates",
    )
    material_code = models.SlugField(max_length=40)
    material_name = models.CharField(max_length=80)
    density_g_per_cm3 = models.DecimalField(max_digits=8, decimal_places=4)
    rate_per_gram_inr = models.DecimalField(max_digits=10, decimal_places=4)
    throughput_cm3_per_hour = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )

    class Meta:
        unique_together = [("pricing_version", "material_code")]
        ordering = ["material_code"]

    def __str__(self) -> str:
        return f"v{self.pricing_version.version} {self.material_name}"


class FinishRate(models.Model):
    """Per-unit finishing charge for a specific PricingConfigVersion."""

    pricing_version = models.ForeignKey(
        PricingConfigVersion,
        on_delete=models.CASCADE,
        related_name="finish_rates",
    )
    finish_name = models.CharField(max_length=80)
    rate_per_unit_inr = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    class Meta:
        unique_together = [("pricing_version", "finish_name")]
        ordering = ["finish_name"]

    def __str__(self) -> str:
        return f"v{self.pricing_version.version} {self.finish_name}"


class QuantityBreak(models.Model):
    """Quantity discount tier for a specific PricingConfigVersion."""

    pricing_version = models.ForeignKey(
        PricingConfigVersion,
        on_delete=models.CASCADE,
        related_name="quantity_breaks",
    )
    min_quantity = models.PositiveIntegerField()
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        unique_together = [("pricing_version", "min_quantity")]
        ordering = ["min_quantity"]

    def __str__(self) -> str:
        return f"v{self.pricing_version.version} {self.min_quantity}+ -> {self.discount_percent}%"
