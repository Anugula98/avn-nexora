from __future__ import annotations

import secrets
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from common import db_constraints as dbc


class PrintingStorageSettings(models.Model):
    """Singleton-style retention and upload limits for 3D model files."""

    max_file_size_mb = models.PositiveIntegerField(default=10)
    abandoned_upload_retention_hours = models.PositiveIntegerField(default=24)
    completed_upload_retention_days = models.PositiveIntegerField(default=30)
    signed_url_expiry_seconds = models.PositiveIntegerField(default=300)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Printing storage settings"
        verbose_name_plural = "Printing storage settings"

    @classmethod
    def get_solo(cls) -> PrintingStorageSettings:
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class ModelFile(models.Model):
    """Uploaded 3D model file stored in private object storage."""

    FORMAT_STL = "stl"
    FORMAT_3MF = "3mf"
    FORMAT_OBJ = "obj"
    FORMAT_STEP = "step"
    FORMAT_CHOICES = [
        (FORMAT_STL, "STL"),
        (FORMAT_3MF, "3MF"),
        (FORMAT_OBJ, "OBJ"),
        (FORMAT_STEP, "STEP (Manual Review Only)"),
    ]

    STATUS_PENDING_UPLOAD = "pending_upload"
    STATUS_UPLOADED = "uploaded"
    STATUS_MANUAL_REVIEW_ONLY = "manual_review_only"
    STATUS_REJECTED = "rejected"
    STATUS_EXPIRED = "expired"
    STATUS_CHOICES = [
        (STATUS_PENDING_UPLOAD, "Pending Upload"),
        (STATUS_UPLOADED, "Uploaded"),
        (STATUS_MANUAL_REVIEW_ONLY, "Manual Review Only"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_EXPIRED, "Expired"),
    ]

    ANALYSIS_PENDING = "pending"
    ANALYSIS_OK = "ok"
    ANALYSIS_WARNING = "warning"
    ANALYSIS_FAILED = "failed"
    ANALYSIS_QUARANTINED = "quarantined"
    ANALYSIS_STATUS_CHOICES = [
        (ANALYSIS_PENDING, "Pending"),
        (ANALYSIS_OK, "OK"),
        (ANALYSIS_WARNING, "Warning"),
        (ANALYSIS_FAILED, "Failed"),
        (ANALYSIS_QUARANTINED, "Quarantined"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="model_files",
    )
    session_key = models.CharField(max_length=64, blank=True, db_index=True)
    original_name = models.CharField(max_length=255)
    size_bytes = models.BigIntegerField(default=0)
    format = models.CharField(max_length=16, choices=FORMAT_CHOICES)
    declared_mime_type = models.CharField(max_length=128, blank=True)
    storage_key = models.CharField(max_length=512, unique=True)
    checksum_sha256 = models.CharField(max_length=64, blank=True)
    status = models.CharField(
        max_length=24,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING_UPLOAD,
        db_index=True,
    )
    rejection_reason = models.CharField(max_length=500, blank=True)
    manual_review_required = models.BooleanField(default=False)
    analysis_status = models.CharField(
        max_length=20,
        choices=ANALYSIS_STATUS_CHOICES,
        default=ANALYSIS_PENDING,
        db_index=True,
    )
    analysis_result = models.JSONField(default=dict, blank=True)
    analysis_error = models.CharField(max_length=500, blank=True)
    analyzed_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    uploaded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.original_name} ({self.format}, {self.status})"


class PrinterProfile(models.Model):
    """Admin-managed printer build volume definitions for model fit checks."""

    name = models.CharField(max_length=120, unique=True)
    build_volume_x_mm = models.PositiveIntegerField(default=0)
    build_volume_y_mm = models.PositiveIntegerField(default=0)
    build_volume_z_mm = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return (
            f"{self.name} ({self.build_volume_x_mm}x"
            f"{self.build_volume_y_mm}x{self.build_volume_z_mm} mm)"
        )


class PrintMaterial(models.Model):
    """Admin-managed 3D printing material (e.g. PLA, PETG, ABS, Resin)."""

    name = models.CharField(max_length=80, unique=True)
    code = models.SlugField(max_length=40, unique=True)
    description = models.CharField(max_length=255, blank=True)
    note = models.CharField(
        "short note", max_length=24, blank=True, default="", db_default="",
        help_text="Shown under the name on the button, for example: Tough",
    )
    density_g_cm3 = models.DecimalField(
        "density (g/cm³)", max_digits=5, decimal_places=3, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0.1"))],
        help_text=(
            "From the maker's data sheet. The shop uses it only for the estimated weight, "
            "which it hides while this is empty."
        ),
    )
    supports_allowed = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class PrintColor(models.Model):
    """Admin-managed colour option compatible with selected materials."""

    name = models.CharField(max_length=80, unique=True)
    hex_code = models.CharField(max_length=7, default="#111827")
    materials = models.ManyToManyField(PrintMaterial, related_name="colors", blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return self.name


class PrintLayerHeight(models.Model):
    """Admin-managed layer height option compatible with selected materials."""

    label = models.CharField(max_length=40, unique=True)
    height_mm = models.DecimalField(max_digits=5, decimal_places=3)
    note = models.CharField(
        "short note", max_length=24, blank=True, default="", db_default="",
        help_text="Shown under the name on the button, for example: Smooth",
    )
    materials = models.ManyToManyField(PrintMaterial, related_name="layer_heights", blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "height_mm"]
        constraints = [
            *dbc.positive("layer", "height_mm"),
        ]

    def __str__(self) -> str:
        return self.label


class PrintInfillOption(models.Model):
    """Admin-managed infill percentage option compatible with selected materials."""

    label = models.CharField(max_length=40, unique=True)
    percentage = models.PositiveIntegerField()
    note = models.CharField(
        "short note", max_length=24, blank=True, default="", db_default="",
        help_text="Shown under the name on the button, for example: Strong",
    )
    materials = models.ManyToManyField(PrintMaterial, related_name="infill_options", blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "percentage"]

    def __str__(self) -> str:
        return self.label


class PrintFinishOption(models.Model):
    """Admin-managed post-processing finish option compatible with selected materials."""

    name = models.CharField(max_length=80, unique=True)
    description = models.CharField(max_length=255, blank=True)
    materials = models.ManyToManyField(PrintMaterial, related_name="finish_options", blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return self.name


class PrintDeliveryOption(models.Model):
    """Admin-managed delivery preference option."""

    name = models.CharField(max_length=80, unique=True)
    code = models.SlugField(max_length=40, unique=True)
    estimated_days_label = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class ModelConfiguration(models.Model):
    """Customer's saved 3D print configuration for an uploaded ModelFile."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    model_file = models.ForeignKey(
        ModelFile,
        on_delete=models.CASCADE,
        related_name="configurations",
    )
    material = models.ForeignKey(PrintMaterial, on_delete=models.PROTECT)
    color = models.ForeignKey(PrintColor, on_delete=models.PROTECT)
    layer_height = models.ForeignKey(PrintLayerHeight, on_delete=models.PROTECT)
    infill = models.ForeignKey(PrintInfillOption, on_delete=models.PROTECT)
    finish = models.ForeignKey(PrintFinishOption, on_delete=models.PROTECT)
    delivery_option = models.ForeignKey(PrintDeliveryOption, on_delete=models.PROTECT)
    supports_enabled = models.BooleanField(default=False)
    quantity = models.PositiveIntegerField(default=1)
    scale_percent = models.DecimalField(max_digits=7, decimal_places=2, default=100)
    scaled_dimensions_mm = models.JSONField(default=dict, blank=True)
    fits_any_printer = models.BooleanField(default=True)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            *dbc.positive("modelcfg", "scale_percent"),
        ]

    def __str__(self) -> str:
        return f"Config {self.id} for {self.model_file.original_name}"


def generate_personalised_order_number() -> str:
    today = timezone.localdate().strftime("%Y%m%d")
    return f"PERS-{today}-{secrets.token_hex(3).upper()}"


class PersonalisedProductType(models.Model):
    """Admin-defined personalised product category with configurable option fields."""

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=255, blank=True)
    option_schema = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class PersonalisedOrder(models.Model):
    """Custom personalised gift/statue order requiring design approval before production."""

    STATUS_SUBMITTED = "submitted"
    STATUS_PREVIEW_UPLOADED = "preview_uploaded"
    STATUS_REVISION_REQUESTED = "revision_requested"
    STATUS_APPROVED = "approved"
    STATUS_IN_PRODUCTION = "in_production"
    STATUS_CHOICES = [
        (STATUS_SUBMITTED, "Submitted"),
        (STATUS_PREVIEW_UPLOADED, "Preview Uploaded"),
        (STATUS_REVISION_REQUESTED, "Revision Requested"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_IN_PRODUCTION, "In Production"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order_number = models.CharField(
        max_length=32,
        unique=True,
        default=generate_personalised_order_number,
        db_index=True,
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="personalised_orders",
    )
    product_type = models.ForeignKey(
        PersonalisedProductType,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    custom_text = models.TextField(blank=True)
    option_values = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=24,
        choices=STATUS_CHOICES,
        default=STATUS_SUBMITTED,
        db_index=True,
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.order_number} ({self.status})"


class PersonalisedAsset(models.Model):
    """Privately stored photo, logo, or staff design preview for a PersonalisedOrder."""

    ROLE_CUSTOMER_PHOTO = "customer_photo"
    ROLE_CUSTOMER_LOGO = "customer_logo"
    ROLE_STAFF_PREVIEW = "staff_preview"
    ROLE_CHOICES = [
        (ROLE_CUSTOMER_PHOTO, "Customer Photo"),
        (ROLE_CUSTOMER_LOGO, "Customer Logo"),
        (ROLE_STAFF_PREVIEW, "Staff Preview"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    personalised_order = models.ForeignKey(
        PersonalisedOrder,
        on_delete=models.CASCADE,
        related_name="assets",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    role = models.CharField(max_length=24, choices=ROLE_CHOICES)
    original_name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=128)
    size_bytes = models.BigIntegerField()
    storage_key = models.CharField(max_length=512, unique=True)
    checksum_sha256 = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class DesignRevision(models.Model):
    """Revision and approval history for a PersonalisedOrder."""

    personalised_order = models.ForeignKey(
        PersonalisedOrder,
        on_delete=models.CASCADE,
        related_name="revisions",
    )
    revision_number = models.PositiveIntegerField()
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    action = models.CharField(max_length=32)
    notes = models.TextField(blank=True)
    preview_asset = models.ForeignKey(
        PersonalisedAsset,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["revision_number", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["personalised_order", "revision_number"],
                name="designrev_unique_number_per_order",
            ),
        ]
