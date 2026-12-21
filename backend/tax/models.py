from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from common import db_constraints as dbc


class TaxTreatmentChoices(models.TextChoices):
    TAXABLE = "taxable", "Taxable"
    NIL_RATED = "nil_rated", "Nil-Rated"
    EXEMPT = "exempt", "Exempt"
    ZERO_RATED = "zero_rated", "Zero-Rated (Exports / SEZ)"
    NON_GST = "non_gst", "Non-GST"


class TaxVerificationStatus(models.TextChoices):
    PENDING = "pending", "Pending Verification"
    VERIFIED = "verified", "Verified"
    REJECTED = "rejected", "Rejected"
    EXPIRED = "expired", "Expired"


class TaxCategory(models.Model):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True, default="")
    tax_treatment = models.CharField(
        max_length=20,
        choices=TaxTreatmentChoices.choices,
        default=TaxTreatmentChoices.TAXABLE,
        db_index=True,
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tax_categories"
        ordering = ["name"]
        verbose_name_plural = "Tax categories"

    def __str__(self) -> str:
        return f"{self.code} - {self.name} ({self.tax_treatment})"


class TaxRate(models.Model):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    tax_category = models.ForeignKey(
        TaxCategory,
        on_delete=models.PROTECT,
        related_name="rates",
    )
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    cgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    sgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    utgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    igst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    cess_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    notification_reference = models.CharField(max_length=160, blank=True, default="")
    source_url = models.URLField(max_length=500, blank=True, default="")
    verification_status = models.CharField(
        max_length=20,
        choices=TaxVerificationStatus.choices,
        default=TaxVerificationStatus.PENDING,
        db_index=True,
    )
    is_active = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tax_rates"
        ordering = ["-effective_from", "code"]
        indexes = [
            models.Index(
                fields=["tax_category", "is_active", "effective_from", "effective_to"],
                name="tax_rate_cat_eff_idx",
            ),
        ]
        constraints = [
            *dbc.percent(
                "taxrate",
                "gst_rate",
                "cgst_rate",
                "sgst_rate",
                "utgst_rate",
                "igst_rate",
                "cess_rate",
            ),
        ]

    def clean(self) -> None:
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")

        for fld in (
            "gst_rate",
            "cgst_rate",
            "sgst_rate",
            "utgst_rate",
            "igst_rate",
            "cess_rate",
        ):
            val = getattr(self, fld)
            if val is not None and (val < 0 or val > Decimal("100")):
                raise ValidationError(f"{fld} must be between 0 and 100.")

        if self.tax_category_id:
            treatment = self.tax_category.tax_treatment
            if treatment != TaxTreatmentChoices.TAXABLE and self.gst_rate > 0:
                raise ValidationError(
                    f"Non-taxable treatment '{treatment}' must have gst_rate = 0.00."
                )

        if self.igst_rate != self.gst_rate and self.gst_rate > 0:
            raise ValidationError("igst_rate must equal gst_rate for taxable slabs.")
        if self.cgst_rate + self.sgst_rate != self.gst_rate:
            raise ValidationError("cgst_rate + sgst_rate must equal gst_rate.")
        if self.cgst_rate + self.utgst_rate != self.gst_rate:
            raise ValidationError("cgst_rate + utgst_rate must equal gst_rate.")

        if self.is_active and self.tax_category_id:
            qs = TaxRate.objects.filter(tax_category_id=self.tax_category_id, is_active=True)
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            qs = qs.filter(
                Q(effective_to__isnull=True) | Q(effective_to__gte=self.effective_from)
            )
            if self.effective_to is not None:
                qs = qs.filter(effective_from__lte=self.effective_to)
            if qs.exists():
                raise ValidationError(
                    "Active TaxRate effective period overlaps an existing active rate "
                    "for this TaxCategory."
                )

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.code} - {self.name} ({self.gst_rate}%)"


class HSNCode(models.Model):
    code = models.CharField(max_length=16, unique=True, db_index=True)
    description = models.TextField(blank=True, default="")
    tax_category = models.ForeignKey(
        TaxCategory,
        on_delete=models.PROTECT,
        related_name="hsn_codes",
    )
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    source_reference = models.CharField(max_length=200, blank=True, default="")
    verification_status = models.CharField(
        max_length=20,
        choices=TaxVerificationStatus.choices,
        default=TaxVerificationStatus.PENDING,
        db_index=True,
    )
    is_active = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hsn_codes"
        ordering = ["code"]

    def clean(self) -> None:
        self.code = (self.code or "").strip()
        if not self.code.isdigit() or len(self.code) not in (4, 6, 8):
            raise ValidationError("HSN code must be 4, 6, or 8 numeric digits.")
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"HSN {self.code}"


class SACCode(models.Model):
    code = models.CharField(max_length=16, unique=True, db_index=True)
    description = models.TextField(blank=True, default="")
    tax_category = models.ForeignKey(
        TaxCategory,
        on_delete=models.PROTECT,
        related_name="sac_codes",
    )
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    source_reference = models.CharField(max_length=200, blank=True, default="")
    verification_status = models.CharField(
        max_length=20,
        choices=TaxVerificationStatus.choices,
        default=TaxVerificationStatus.PENDING,
        db_index=True,
    )
    is_active = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sac_codes"
        ordering = ["code"]

    def clean(self) -> None:
        self.code = (self.code or "").strip()
        if not self.code.isdigit() or len(self.code) != 6 or not self.code.startswith("99"):
            raise ValidationError("SAC code must be a 6-digit numeric code starting with '99'.")
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"SAC {self.code}"


class ProductTaxMapping(models.Model):
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.CASCADE,
        related_name="tax_mappings",
    )
    hsn_code = models.ForeignKey(
        HSNCode,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="product_mappings",
    )
    sac_code = models.ForeignKey(
        SACCode,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="product_mappings",
    )
    tax_category = models.ForeignKey(
        TaxCategory,
        on_delete=models.PROTECT,
        related_name="product_mappings",
    )
    price_includes_tax = models.BooleanField(default=True)
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    verification_status = models.CharField(
        max_length=20,
        choices=TaxVerificationStatus.choices,
        default=TaxVerificationStatus.PENDING,
        db_index=True,
    )
    is_active = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "product_tax_mappings"
        ordering = ["-effective_from", "-id"]
        indexes = [
            models.Index(
                fields=["product", "is_active", "verification_status", "effective_from"],
                name="prod_tax_lookup_idx",
            ),
        ]

    def clean(self) -> None:
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")
        if self.hsn_code_id and self.sac_code_id:
            raise ValidationError("Specify either hsn_code or sac_code, not both.")
        if self.product_id:
            if self.product.product_type == "service" and self.hsn_code_id:
                raise ValidationError("Service products must use SAC codes rather than HSN codes.")
            if self.product.product_type != "service" and self.sac_code_id:
                raise ValidationError("Physical goods must use HSN codes rather than SAC codes.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        code = (
            self.hsn_code.code
            if self.hsn_code
            else (self.sac_code.code if self.sac_code else self.tax_category.code)
        )
        return f"{self.product.slug} -> {code}"


class VariantTaxMapping(models.Model):
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.CASCADE,
        related_name="tax_mappings",
    )
    hsn_code = models.ForeignKey(
        HSNCode,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="variant_mappings",
    )
    sac_code = models.ForeignKey(
        SACCode,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="variant_mappings",
    )
    tax_category = models.ForeignKey(
        TaxCategory,
        on_delete=models.PROTECT,
        related_name="variant_mappings",
    )
    price_includes_tax = models.BooleanField(default=True)
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    verification_status = models.CharField(
        max_length=20,
        choices=TaxVerificationStatus.choices,
        default=TaxVerificationStatus.PENDING,
        db_index=True,
    )
    is_active = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "variant_tax_mappings"
        ordering = ["-effective_from", "-id"]
        indexes = [
            models.Index(
                fields=["variant", "is_active", "verification_status", "effective_from"],
                name="var_tax_lookup_idx",
            ),
        ]

    def clean(self) -> None:
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")
        if self.hsn_code_id and self.sac_code_id:
            raise ValidationError("Specify either hsn_code or sac_code, not both.")
        if self.variant_id:
            ptype = self.variant.product.product_type
            if ptype == "service" and self.hsn_code_id:
                raise ValidationError("Service variants must use SAC codes rather than HSN codes.")
            if ptype != "service" and self.sac_code_id:
                raise ValidationError("Physical goods variants must use HSN codes.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        code = (
            self.hsn_code.code
            if self.hsn_code
            else (self.sac_code.code if self.sac_code else self.tax_category.code)
        )
        return f"{self.variant.sku} -> {code}"


class JurisdictionTypeChoices(models.TextChoices):
    STATE = "state", "State (SGST)"
    UT_WITH_LEGISLATURE = "ut_with_legislature", "Union Territory with Legislature (SGST)"
    UT_WITHOUT_LEGISLATURE = "ut_without_legislature", "Union Territory (UTGST)"


class TaxJurisdiction(models.Model):
    country_code = models.CharField(max_length=2, default="IN")
    state_code = models.CharField(max_length=4, unique=True, db_index=True)
    state_name = models.CharField(max_length=100, unique=True)
    jurisdiction_type = models.CharField(
        max_length=32,
        choices=JurisdictionTypeChoices.choices,
        default=JurisdictionTypeChoices.STATE,
        db_index=True,
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tax_jurisdictions"
        ordering = ["state_code"]

    def __str__(self) -> str:
        return f"{self.state_code} - {self.state_name}"


class TaxRule(models.Model):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    priority = models.PositiveIntegerField(default=100, db_index=True)
    conditions = models.JSONField(default=dict)
    tax_treatment = models.CharField(
        max_length=20,
        choices=TaxTreatmentChoices.choices,
        default=TaxTreatmentChoices.TAXABLE,
    )
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tax_rules"
        ordering = ["priority", "code"]

    def clean(self) -> None:
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("effective_to must be on or after effective_from.")
        if not isinstance(self.conditions, dict):
            raise ValidationError("conditions must be a JSON object.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.code} - {self.name} ({self.tax_treatment})"
