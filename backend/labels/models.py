"""Barcodes and product labels (ABMS phase L1).

Design rules (docs/abms/00_repo_audit.md):

* Variants are referenced by ``variant_id`` (like ``inventory``), never by foreign key, and read
  through ``catalog.services``: the catalogue stays the single product master.
* A label layout is validated JSON (``labels.schema``), never HTML or code.
* A published layout version and every job item are immutable, so a printed label can always be
  traced to the exact layout and data it used. Corrections are a new version or a new job.
* Print history is append-only. Every reprint needs a reason (BR-013).
"""

from __future__ import annotations

import secrets
from typing import Any

from django.conf import settings
from django.db import models
from django.db.models import Q

from common.db_constraints import positive


def generate_job_number() -> str:
    return f"LBL-{secrets.token_hex(5).upper()}"


class BarcodeCounter(models.Model):
    """Next number for in-store barcodes. One row per prefix, locked while it is used."""

    prefix = models.CharField(max_length=8, unique=True)
    last_number = models.PositiveBigIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.prefix}: {self.last_number}"


class BarcodeIdentifier(models.Model):
    """A scannable code that identifies one catalogue variant.

    A value is unique across the table (BR-005): scanning it can only mean one variant. A variant
    may hold several codes (the maker's EAN and an in-store one), with at most one primary.
    Codes are retired (``is_active=False``), never deleted, so an old label still resolves.
    """

    TYPE_EAN13 = "ean13"
    TYPE_CODE128 = "code128"
    TYPES = [(TYPE_EAN13, "EAN-13"), (TYPE_CODE128, "Code 128")]

    SOURCE_GENERATED = "generated"
    SOURCE_MANUFACTURER = "manufacturer"
    SOURCE_IMPORTED = "imported"
    SOURCES = [
        (SOURCE_GENERATED, "Generated in store"),
        (SOURCE_MANUFACTURER, "From the manufacturer"),
        (SOURCE_IMPORTED, "Imported"),
    ]

    variant_id = models.PositiveBigIntegerField(db_index=True)
    barcode_type = models.CharField(max_length=16, choices=TYPES)
    value = models.CharField(max_length=64, unique=True)
    is_primary = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    source = models.CharField(max_length=16, choices=SOURCES, default=SOURCE_GENERATED)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["variant_id", "-is_primary", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["variant_id"],
                condition=Q(is_primary=True, is_active=True),
                name="barcode_one_primary_per_variant",
            ),
            models.CheckConstraint(
                condition=Q(is_primary=False) | Q(is_active=True),
                name="barcode_primary_must_be_active",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.value} (variant {self.variant_id})"


class LabelTemplate(models.Model):
    CATEGORY_MRP = "mrp"
    CATEGORY_BARCODE = "barcode"
    CATEGORY_PRODUCT = "product"
    CATEGORY_SHIPPING = "shipping"
    CATEGORY_A4 = "a4"
    CATEGORY_WARRANTY = "warranty"
    CATEGORY_BATCH = "batch"
    CATEGORIES = [
        (CATEGORY_MRP, "MRP"),
        (CATEGORY_BARCODE, "Barcode"),
        (CATEGORY_PRODUCT, "Product"),
        (CATEGORY_SHIPPING, "Shipping"),
        (CATEGORY_A4, "A4 sheet"),
        (CATEGORY_WARRANTY, "Warranty"),
        (CATEGORY_BATCH, "Batch"),
    ]

    code = models.SlugField(max_length=48, unique=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=16, choices=CATEGORIES, db_index=True)
    width_mm = models.DecimalField(max_digits=6, decimal_places=2)
    height_mm = models.DecimalField(max_digits=6, decimal_places=2)
    # Optional A4 (or other) sheet grid; empty means one label per page, as on a label roll.
    sheet_config = models.JSONField(default=dict, blank=True)
    is_system = models.BooleanField(
        default=False, help_text="Starter template. Copy it to change the size."
    )
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "code"]
        constraints = [*positive("lbltpl", "width_mm", "height_mm")]

    def __str__(self) -> str:
        return f"{self.code} - {self.name} ({self.width_mm} x {self.height_mm} mm)"


class LabelTemplateVersion(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_PUBLISHED = "published"
    STATUS_ARCHIVED = "archived"
    STATUSES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_PUBLISHED, "Published"),
        (STATUS_ARCHIVED, "Archived"),
    ]

    template = models.ForeignKey(LabelTemplate, on_delete=models.PROTECT, related_name="versions")
    version = models.PositiveIntegerField()
    # Size at the time of this version: a later edit of the template must not change old labels.
    width_mm = models.DecimalField(max_digits=6, decimal_places=2)
    height_mm = models.DecimalField(max_digits=6, decimal_places=2)
    sheet_config = models.JSONField(default=dict, blank=True)
    schema_json = models.JSONField(default=dict)
    status = models.CharField(max_length=16, choices=STATUSES, default=STATUS_DRAFT, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["template_id", "-version"]
        constraints = [
            models.UniqueConstraint(fields=["template", "version"], name="lbltplver_unique"),
            models.UniqueConstraint(
                fields=["template"],
                condition=Q(status="published"),
                name="lbltplver_one_published",
            ),
            models.UniqueConstraint(
                fields=["template"], condition=Q(status="draft"), name="lbltplver_one_draft"
            ),
            *positive("lbltplver", "width_mm", "height_mm"),
        ]

    def __str__(self) -> str:
        return f"{self.template.code} v{self.version} ({self.status})"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            stored = type(self).objects.only("status", "schema_json").get(pk=self.pk)
            if stored.status != self.STATUS_DRAFT:
                only_archiving = (
                    stored.status == self.STATUS_PUBLISHED
                    and self.status == self.STATUS_ARCHIVED
                    and stored.schema_json == self.schema_json
                )
                if not only_archiving:
                    raise PermissionError(
                        "A published layout is immutable. Save a new draft version instead."
                    )
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        if self.status != self.STATUS_DRAFT:
            raise PermissionError("Published layouts are kept so old labels stay traceable.")
        return super().delete(*args, **kwargs)


class LabelJob(models.Model):
    STATUS_CREATED = "created"
    STATUS_RENDERED = "rendered"
    STATUSES = [(STATUS_CREATED, "Created"), (STATUS_RENDERED, "Rendered")]

    job_number = models.CharField(
        max_length=32, unique=True, default=generate_job_number, db_index=True
    )
    template_version = models.ForeignKey(
        LabelTemplateVersion, on_delete=models.PROTECT, related_name="jobs"
    )
    status = models.CharField(max_length=16, choices=STATUSES, default=STATUS_CREATED)
    # Client-generated key: sending the same request twice returns the same job.
    idempotency_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    declarations = models.JSONField(default=dict, blank=True)
    warnings = models.JSONField(default=list, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return self.job_number


class LabelJobItem(models.Model):
    job = models.ForeignKey(LabelJob, on_delete=models.CASCADE, related_name="items")
    variant_id = models.PositiveBigIntegerField(db_index=True)
    copies = models.PositiveIntegerField(default=1)
    # Everything printed on the label, as it was when the job was made.
    data_snapshot = models.JSONField(default=dict)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(copies__gte=1) & Q(copies__lte=5000), name="lbljobitem_copies_1_5000"
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise PermissionError("Label job items are immutable. Make a new job.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("Label job items cannot be deleted.")


class LabelPrintEvent(models.Model):
    """Append-only history of every time a job was rendered for printing."""

    ACTION_RENDERED = "rendered"
    ACTION_REPRINTED = "reprinted"
    ACTIONS = [(ACTION_RENDERED, "Rendered"), (ACTION_REPRINTED, "Reprinted")]
    OUTPUTS = [("pdf", "PDF"), ("zpl", "ZPL (thermal)")]

    job = models.ForeignKey(LabelJob, on_delete=models.PROTECT, related_name="events")
    action = models.CharField(max_length=16, choices=ACTIONS)
    copies_total = models.PositiveIntegerField()
    output = models.CharField(max_length=8, choices=OUTPUTS, default="pdf")
    reason = models.CharField(max_length=255, blank=True, default="")
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(action="rendered") | ~Q(reason=""), name="lblevent_reprint_needs_reason"
            ),
            models.CheckConstraint(condition=Q(copies_total__gte=1), name="lblevent_copies_gte1"),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise PermissionError("Print history is append-only.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("Print history cannot be deleted.")


__all__ = [
    "BarcodeCounter",
    "BarcodeIdentifier",
    "LabelJob",
    "LabelJobItem",
    "LabelPrintEvent",
    "LabelTemplate",
    "LabelTemplateVersion",
]
