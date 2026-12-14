from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

MAX_DAYS = 366


class AccountingExport(models.Model):
    """A finance user's request for the accounting files of one seller and date range."""

    STATUS_WAITING = "waiting"
    STATUS_READY = "ready"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_WAITING, "Waiting"),
        (STATUS_READY, "Ready"),
        (STATUS_FAILED, "Failed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    seller = models.ForeignKey("checkout.Seller", on_delete=models.PROTECT, related_name="+")
    date_from = models.DateField("from")
    date_to = models.DateField("to", help_text="Included. Dates are in Indian time.")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_WAITING)
    # In the database: the worker that builds the file and the web server share no disk.
    content = models.BinaryField(null=True, blank=True, editable=False)
    expires_at = models.DateTimeField("available until", null=True, blank=True)

    class Meta:
        ordering = ["-requested_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(date_to__gte=models.F("date_from")), name="acctexport_date_order"
            )
        ]

    def __str__(self) -> str:
        return f"{self.seller} {self.date_from} to {self.date_to}"

    def clean(self) -> None:
        if self.date_from is None or self.date_to is None:
            return
        if self.date_to < self.date_from:
            raise ValidationError({"date_to": "This is before the start date."})
        if self.date_to > timezone.localdate():
            raise ValidationError({"date_to": "This is in the future."})
        if (self.date_to - self.date_from).days >= MAX_DAYS:
            raise ValidationError({"date_to": f"Choose at most {MAX_DAYS} days."})

    @property
    def filename(self) -> str:
        return f"accounting_{self.seller_id}_{self.date_from}_{self.date_to}.zip"
