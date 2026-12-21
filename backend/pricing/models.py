from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from common import db_constraints as dbc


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
        constraints = [
            *dbc.non_negative(
                "pcv",
                "machine_rate_per_hour_inr",
                "electricity_rate_per_hour_inr",
                "depreciation_rate_per_hour_inr",
                "labour_per_unit_inr",
                "packaging_per_unit_inr",
                "minimum_charge_inr",
                "default_throughput_cm3_per_hour",
                "infill_shell_factor",
                "markup_percent",
            ),
            *dbc.percent("pcv", "wastage_percent", "gst_rate_percent"),
        ]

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
        constraints = [
            *dbc.positive("matrate", "density_g_per_cm3"),
            *dbc.non_negative("matrate", "rate_per_gram_inr", "throughput_cm3_per_hour"),
        ]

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
        constraints = [
            *dbc.non_negative("finrate", "rate_per_unit_inr"),
        ]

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
        constraints = [
            *dbc.percent("qtybreak", "discount_percent"),
        ]

    def __str__(self) -> str:
        return f"v{self.pricing_version.version} {self.min_quantity}+ -> {self.discount_percent}%"


class Currency(models.Model):
    code = models.CharField(max_length=8, unique=True)
    name = models.CharField(max_length=80)
    symbol = models.CharField(max_length=8, default="₹")
    decimal_places = models.PositiveSmallIntegerField(default=2)
    is_default = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "currencies"
        ordering = ["-is_default", "code"]
        verbose_name_plural = "Currencies"

    def clean(self) -> None:
        self.code = (self.code or "").strip().upper()
        if not self.code:
            raise ValidationError("Currency code is required.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.code} ({self.symbol})"


class CustomerPriceGroup(models.Model):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True, default="")
    priority = models.PositiveIntegerField(default=100, db_index=True)
    requires_approval = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "customer_price_groups"
        ordering = ["priority", "code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class PriceList(models.Model):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    currency = models.ForeignKey(
        Currency,
        on_delete=models.PROTECT,
        related_name="price_lists",
    )
    customer_price_group = models.ForeignKey(
        CustomerPriceGroup,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="price_lists",
    )
    priority = models.PositiveIntegerField(default=100, db_index=True)
    price_includes_tax = models.BooleanField(default=True)
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    is_default = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "price_lists"
        ordering = ["-is_default", "priority", "code"]

    def clean(self) -> None:
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.code} - {self.name} ({self.currency.code})"


class PriceListItem(models.Model):
    price_list = models.ForeignKey(
        PriceList,
        on_delete=models.CASCADE,
        related_name="items",
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.CASCADE,
        related_name="price_list_items",
    )
    selling_price = models.DecimalField(max_digits=12, decimal_places=2)
    mrp = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    minimum_selling_price = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "price_list_items"
        ordering = ["-effective_from", "variant_id"]
        indexes = [
            models.Index(
                fields=["price_list", "variant", "is_active", "effective_from"],
                name="pli_list_var_eff_idx",
            ),
        ]
        constraints = [
            *dbc.non_negative("pli", "selling_price", "mrp", "minimum_selling_price"),
            dbc.lte("pli", "minimum_selling_price", "selling_price"),
            dbc.lte("pli", "selling_price", "mrp"),
        ]

    def clean(self) -> None:
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")
        if self.selling_price < 0:
            raise ValidationError("selling_price cannot be negative.")
        if self.mrp is not None and self.mrp < self.selling_price:
            raise ValidationError("mrp must be >= selling_price.")
        if (
            self.minimum_selling_price is not None
            and self.selling_price < self.minimum_selling_price
        ):
            raise ValidationError("selling_price cannot be below minimum_selling_price.")

        if self.is_active and self.price_list_id and self.variant_id:
            qs = PriceListItem.objects.filter(
                price_list_id=self.price_list_id,
                variant_id=self.variant_id,
                is_active=True,
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            qs = qs.filter(
                Q(effective_to__isnull=True) | Q(effective_to__gte=self.effective_from)
            )
            if self.effective_to is not None:
                qs = qs.filter(effective_from__lte=self.effective_to)
            if qs.exists():
                raise ValidationError(
                    "Active PriceListItem overlaps an existing active price for this SKU and list."
                )

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.price_list.code} | {self.variant.sku}: {self.selling_price}"


class QuantityPriceTier(models.Model):
    METHOD_FIXED = "fixed_unit_price"
    METHOD_DISCOUNT = "discount_percentage"
    PRICING_METHODS = [
        (METHOD_FIXED, "Fixed Unit Price"),
        (METHOD_DISCOUNT, "Discount Percentage"),
    ]

    price_list_item = models.ForeignKey(
        PriceListItem,
        on_delete=models.CASCADE,
        related_name="quantity_tiers",
    )
    minimum_quantity = models.PositiveIntegerField()
    maximum_quantity = models.PositiveIntegerField(null=True, blank=True)
    pricing_method = models.CharField(
        max_length=24, choices=PRICING_METHODS, default=METHOD_DISCOUNT
    )
    discount_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0.00")
    )
    fixed_unit_price = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "quantity_price_tiers"
        ordering = ["minimum_quantity"]
        constraints = [
            *dbc.percent("qpt", "discount_percentage"),
            *dbc.non_negative("qpt", "fixed_unit_price"),
        ]

    def clean(self) -> None:
        if self.minimum_quantity < 1:
            raise ValidationError("minimum_quantity must be >= 1.")
        if self.maximum_quantity is not None and self.maximum_quantity < self.minimum_quantity:
            raise ValidationError("maximum_quantity must be >= minimum_quantity.")
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")
        if self.pricing_method == self.METHOD_FIXED and self.fixed_unit_price is None:
            raise ValidationError("fixed_unit_price is required for fixed_unit_price method.")
        if self.discount_percentage < 0 or self.discount_percentage > Decimal("100"):
            raise ValidationError("discount_percentage must be between 0 and 100.")

        if self.is_active and self.price_list_item_id:
            qs = QuantityPriceTier.objects.filter(
                price_list_item_id=self.price_list_item_id,
                is_active=True,
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            qs = qs.filter(
                Q(maximum_quantity__isnull=True) | Q(maximum_quantity__gte=self.minimum_quantity)
            )
            if self.maximum_quantity is not None:
                qs = qs.filter(minimum_quantity__lte=self.maximum_quantity)
            if qs.exists():
                raise ValidationError("Active quantity tier overlaps an existing quantity range.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        hi = str(self.maximum_quantity) if self.maximum_quantity else "+"
        return f"{self.price_list_item.variant.sku} [{self.minimum_quantity}-{hi}]"


class CostPrice(models.Model):
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.CASCADE,
        related_name="cost_prices",
    )
    currency = models.ForeignKey(
        Currency,
        on_delete=models.PROTECT,
        related_name="cost_prices",
    )
    procurement_cost = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    manufacturing_cost = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    packaging_cost = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    shipping_cost = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    handling_cost = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    other_cost = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "cost_prices"
        ordering = ["-effective_from", "variant_id"]
        constraints = [
            *dbc.non_negative(
                "cost",
                "procurement_cost",
                "manufacturing_cost",
                "packaging_cost",
                "shipping_cost",
                "handling_cost",
                "other_cost",
            ),
        ]

    @property
    def total_cost(self) -> Decimal:
        return (
            self.procurement_cost
            + self.manufacturing_cost
            + self.packaging_cost
            + self.shipping_cost
            + self.handling_cost
            + self.other_cost
        )

    def clean(self) -> None:
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"Cost {self.variant.sku}: {self.total_cost} {self.currency.code}"


class PriceHistory(models.Model):
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.CASCADE,
        related_name="price_history",
    )
    price_list = models.ForeignKey(
        PriceList,
        on_delete=models.CASCADE,
        related_name="price_history",
    )
    previous_price = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    new_price = models.DecimalField(max_digits=12, decimal_places=2)
    previous_mrp = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    new_mrp = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    change_reason = models.CharField(max_length=255, blank=True, default="")
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="price_changes",
    )
    changed_at = models.DateTimeField(default=timezone.now, editable=False, db_index=True)

    class Meta:
        db_table = "price_history"
        ordering = ["-changed_at", "-id"]
        constraints = [
            *dbc.non_negative(
                "pricehist",
                "previous_price",
                "new_price",
                "previous_mrp",
                "new_mrp",
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise PermissionError("PriceHistory records are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("PriceHistory records cannot be deleted.")

    def __str__(self) -> str:
        return f"{self.variant.sku} -> {self.new_price} ({self.changed_at:%Y-%m-%d})"


class PricingRule(models.Model):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    conditions = models.JSONField(default=dict)
    actions = models.JSONField(default=dict)
    priority = models.PositiveIntegerField(default=100, db_index=True)
    is_stackable = models.BooleanField(default=False)
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pricing_rules"
        ordering = ["priority", "code"]

    def clean(self) -> None:
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")
        if not isinstance(self.conditions, dict) or not isinstance(self.actions, dict):
            raise ValidationError("conditions and actions must be JSON objects.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.code} - {self.name} (prio {self.priority})"


class CurrencyExchangeRate(models.Model):
    source_currency = models.ForeignKey(
        Currency,
        on_delete=models.CASCADE,
        related_name="outgoing_exchange_rates",
    )
    target_currency = models.ForeignKey(
        Currency,
        on_delete=models.CASCADE,
        related_name="incoming_exchange_rates",
    )
    exchange_rate = models.DecimalField(max_digits=14, decimal_places=6)
    source_reference = models.CharField(max_length=160, blank=True, default="")
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=False, db_index=True)

    class Meta:
        db_table = "currency_exchange_rates"
        ordering = ["-effective_from"]
        constraints = [
            *dbc.positive("fxrate", "exchange_rate"),
        ]

    def clean(self) -> None:
        if self.source_currency_id and self.source_currency_id == self.target_currency_id:
            raise ValidationError("source_currency and target_currency must differ.")
        if self.exchange_rate <= 0:
            raise ValidationError("exchange_rate must be positive.")
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return (
            f"1 {self.source_currency.code} = {self.exchange_rate} {self.target_currency.code}"
        )
