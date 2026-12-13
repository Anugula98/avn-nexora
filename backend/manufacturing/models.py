from __future__ import annotations

import secrets
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from common import db_constraints as dbc


class Printer(models.Model):
    """Registered 3D printer with admin-entered specifications and maintenance schedule."""

    STATUS_AVAILABLE = "available"
    STATUS_PRINTING = "printing"
    STATUS_MAINTENANCE = "maintenance"
    STATUS_OFFLINE = "offline"
    STATUS_CHOICES = [
        (STATUS_AVAILABLE, "Available"),
        (STATUS_PRINTING, "Printing"),
        (STATUS_MAINTENANCE, "Maintenance"),
        (STATUS_OFFLINE, "Offline"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, unique=True)
    model_name = models.CharField(max_length=120)
    build_volume_x_mm = models.PositiveIntegerField(default=0)
    build_volume_y_mm = models.PositiveIntegerField(default=0)
    build_volume_z_mm = models.PositiveIntegerField(default=0)
    nozzle_sizes_mm = models.JSONField(default=list, blank=True)
    supported_materials = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=24,
        choices=STATUS_CHOICES,
        default=STATUS_OFFLINE,
        db_index=True,
    )
    maintenance_interval_days = models.PositiveIntegerField(default=30)
    next_maintenance_due_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_reminder_sent_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.status})"


class MaintenanceLog(models.Model):
    """Maintenance record for a registered Printer."""

    printer = models.ForeignKey(
        Printer,
        on_delete=models.CASCADE,
        related_name="maintenance_logs",
    )
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    maintenance_type = models.CharField(max_length=80)
    notes = models.TextField(blank=True)
    performed_at = models.DateTimeField(default=timezone.now)
    next_due_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-performed_at", "-id"]


class Spool(models.Model):
    """Filament/resin spool tracked in manufacturing and linked to Phase 1 inventory."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    spool_code = models.CharField(max_length=64, unique=True, db_index=True)
    material_code = models.SlugField(max_length=40, db_index=True)
    color_name = models.CharField(max_length=80)
    starting_weight_g = models.DecimalField(max_digits=10, decimal_places=2)
    remaining_weight_g = models.DecimalField(max_digits=10, decimal_places=2)
    low_weight_threshold_g = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("100.00"),
    )
    supplier_name = models.CharField(max_length=120, blank=True)
    batch_number = models.CharField(max_length=80, blank=True)
    inventory_variant_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    inventory_warehouse_id = models.PositiveBigIntegerField(null=True, blank=True)
    inventory_movement_id = models.PositiveBigIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            *dbc.non_negative(
                "spool",
                "starting_weight_g",
                "remaining_weight_g",
                "low_weight_threshold_g",
            ),
            dbc.lte("spool", "remaining_weight_g", "starting_weight_g"),
        ]

    def __str__(self) -> str:
        return f"{self.spool_code} ({self.material_code} {self.remaining_weight_g}g)"


def generate_job_number() -> str:
    today = timezone.localdate().strftime("%Y%m%d")
    return f"JOB-{today}-{secrets.token_hex(3).upper()}"


class PrintJob(models.Model):
    """Manufacturing print job created from a paid quote or approved personalised order."""

    SOURCE_QUOTE = "quote_order"
    SOURCE_PERSONALISED = "personalised_order"
    SOURCE_CHOICES = [
        (SOURCE_QUOTE, "Quote Order"),
        (SOURCE_PERSONALISED, "Personalised Order"),
    ]

    STATUS_QUEUED = "queued"
    STATUS_ASSIGNED = "assigned"
    STATUS_PRINTING = "printing"
    STATUS_PAUSED = "paused"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"
    STATUS_QC_PASSED = "qc_passed"
    STATUS_PACKED = "packed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_QUEUED, "Queued"),
        (STATUS_ASSIGNED, "Assigned"),
        (STATUS_PRINTING, "Printing"),
        (STATUS_PAUSED, "Paused"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_FAILED, "Failed"),
        (STATUS_QC_PASSED, "QC Passed"),
        (STATUS_PACKED, "Packed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job_number = models.CharField(
        max_length=32,
        unique=True,
        default=generate_job_number,
        db_index=True,
    )
    source_type = models.CharField(max_length=24, choices=SOURCE_CHOICES, default=SOURCE_QUOTE)
    order = models.ForeignKey(
        "orders.Order", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    quote_id = models.UUIDField(null=True, blank=True, unique=True)
    personalised_order_id = models.UUIDField(null=True, blank=True, unique=True)
    model_file_id = models.UUIDField(null=True, blank=True)
    material_code = models.SlugField(max_length=40, db_index=True)
    color_name = models.CharField(max_length=80, blank=True)
    settings_snapshot = models.JSONField(default=dict, blank=True)
    priority = models.PositiveSmallIntegerField(default=3, db_index=True)
    due_at = models.DateTimeField(null=True, blank=True, db_index=True)
    assigned_printer = models.ForeignKey(
        Printer,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="print_jobs",
    )
    assigned_operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_print_jobs",
    )
    assigned_spool = models.ForeignKey(
        Spool,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="print_jobs",
    )
    parent_job = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reprints",
    )
    status = models.CharField(
        max_length=24,
        choices=STATUS_CHOICES,
        default=STATUS_QUEUED,
        db_index=True,
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.CharField(max_length=500, blank=True)
    failure_photo_key = models.CharField(max_length=512, blank=True)
    wasted_grams = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        default=Decimal("0.0000"),
    )
    estimated_time_hours = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        default=Decimal("0.0000"),
    )
    actual_time_hours = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        null=True,
        blank=True,
    )
    estimated_grams = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        default=Decimal("0.0000"),
    )
    actual_grams = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["priority", "due_at", "created_at"]
        constraints = [
            *dbc.non_negative(
                "printjob",
                "wasted_grams",
                "estimated_time_hours",
                "actual_time_hours",
                "estimated_grams",
                "actual_grams",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.job_number} ({self.status})"


class PrintJobEvent(models.Model):
    """Timestamped operator state-change log for a PrintJob."""

    job = models.ForeignKey(
        PrintJob,
        on_delete=models.CASCADE,
        related_name="events",
    )
    from_status = models.CharField(max_length=24, blank=True)
    to_status = models.CharField(max_length=24)
    action = models.CharField(max_length=32)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class QCChecklistTemplate(models.Model):
    """Admin-configurable quality inspection checklist template."""

    name = models.CharField(max_length=120, unique=True)
    items = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.name


class QualityInspection(models.Model):
    """Quality inspection record for a completed PrintJob."""

    job = models.ForeignKey(
        PrintJob,
        on_delete=models.CASCADE,
        related_name="inspections",
    )
    inspector = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    checklist_results = models.JSONField(default=dict, blank=True)
    passed = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    photo_key = models.CharField(max_length=512, blank=True)
    rework_triggered = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class PackingChecklist(models.Model):
    """Packing verification before handoff to Phase 2 shipping."""

    job = models.OneToOneField(
        PrintJob,
        on_delete=models.CASCADE,
        related_name="packing_record",
    )
    packed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    checklist_results = models.JSONField(default=dict, blank=True)
    package_weight_grams = models.PositiveIntegerField(default=500)
    dimensions_cm = models.CharField(max_length=40, default="20x20x20")
    notes = models.TextField(blank=True)
    packed_at = models.DateTimeField(auto_now_add=True)


class JobCostRecord(models.Model):
    """Actual manufacturing cost breakdown for a PrintJob."""

    job = models.OneToOneField(
        PrintJob,
        on_delete=models.CASCADE,
        related_name="cost_record",
    )
    material_cost_inr = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    machine_cost_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    labour_cost_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_actual_cost_inr = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            *dbc.non_negative(
                "jobcost",
                "material_cost_inr",
                "machine_cost_inr",
                "labour_cost_inr",
                "total_actual_cost_inr",
            ),
        ]
