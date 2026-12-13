"""Outbox of business events (docs/ARCHITECTURE.md, "Domain events")."""

from __future__ import annotations

import uuid
from typing import Any

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.db.models import Q
from django.utils import timezone


class EventType(models.TextChoices):
    ORDER_PLACED = "order.placed"
    ORDER_PAID = "order.paid"
    ORDER_CANCELLED = "order.cancelled"
    SHIPMENT_CREATED = "shipment.created"
    SHIPMENT_DELIVERED = "shipment.delivered"
    REFUND_ISSUED = "refund.issued"
    INVOICE_ISSUED = "invoice.issued"
    STOCK_MOVED = "stock.moved"
    RETURN_REQUESTED = "return.requested"
    QUOTE_ACCEPTED = "quote.accepted"
    PRINT_JOB_COMPLETED = "print_job.completed"


#: What the publisher may change. Everything else is fixed once written.
DELIVERY_FIELDS = frozenset(
    {"processed", "processed_at", "handled_by", "attempts", "last_error", "next_attempt_at"}
)


class DomainEventQuerySet(models.QuerySet["DomainEvent"]):
    def update(self, **kwargs: Any) -> int:
        if not DELIVERY_FIELDS.issuperset(kwargs):
            raise PermissionError("DomainEvent is append-only and cannot be changed.")
        return super().update(**kwargs)

    def bulk_update(self, *args: Any, **kwargs: Any) -> int:
        raise PermissionError("DomainEvent is append-only and cannot be changed.")

    def delete(self) -> tuple[int, dict[str, int]]:
        raise PermissionError("DomainEvent is append-only and cannot be deleted.")


class DomainEvent(models.Model):
    """Something that happened, saved in the same transaction as the change itself."""

    event_id = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    event_type = models.CharField(max_length=64, db_index=True)
    aggregate_type = models.CharField(max_length=100)
    aggregate_id = models.CharField(max_length=64)
    payload = models.JSONField(default=dict, encoder=DjangoJSONEncoder)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    occurred_at = models.DateTimeField(default=timezone.now, editable=False)

    processed = models.BooleanField(default=False)
    processed_at = models.DateTimeField(null=True, blank=True)
    handled_by = models.JSONField(default=list, help_text="Handlers that have finished.")
    attempts = models.PositiveIntegerField(default=0, help_text="Failed attempts.")
    last_error = models.CharField(max_length=255, blank=True, default="")
    next_attempt_at = models.DateTimeField(default=timezone.now)

    objects = DomainEventQuerySet.as_manager()

    class Meta:
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["aggregate_type", "aggregate_id"], name="event_aggregate_idx"),
            models.Index(fields=["id"], condition=Q(processed=False), name="event_pending_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.event_type} {self.aggregate_type}({self.aggregate_id})"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise PermissionError("DomainEvent is append-only and cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("DomainEvent is append-only and cannot be deleted.")
