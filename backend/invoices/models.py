from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db import models


class InvoiceCounter(models.Model):
    DOC_INVOICE = "invoice"
    DOC_CREDIT_NOTE = "credit_note"

    DOC_TYPES = [
        (DOC_INVOICE, "Invoice"),
        (DOC_CREDIT_NOTE, "Credit Note"),
    ]

    financial_year = models.CharField(max_length=16)
    doc_type = models.CharField(max_length=20, choices=DOC_TYPES)
    prefix = models.CharField(max_length=20, default="AVN-INV")
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("financial_year", "doc_type")]


class ImmutableQuerySet(models.QuerySet[Any]):
    def update(self, **kwargs: Any) -> int:
        raise PermissionError("Issued invoices and credit notes are immutable.")

    def delete(self) -> tuple[int, dict[str, int]]:
        raise PermissionError("Issued invoices and credit notes cannot be deleted.")


class ImmutableManager(models.Manager.from_queryset(ImmutableQuerySet)):  # type: ignore[misc]
    """Manager blocking bulk updates/deletes on issued fiscal documents."""


class Invoice(models.Model):
    invoice_number = models.CharField(max_length=40, unique=True, db_index=True)
    financial_year = models.CharField(max_length=16, db_index=True)
    order_id = models.PositiveBigIntegerField(unique=True, db_index=True)
    user_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    customer_email = models.EmailField()
    buyer_gstin = models.CharField(max_length=15, blank=True, default="")
    place_of_supply = models.CharField(max_length=100)
    seller_snapshot = models.JSONField(default=dict)
    buyer_snapshot = models.JSONField(default=dict)
    lines_snapshot = models.JSONField(default=list)
    subtotal_inr = models.DecimalField(max_digits=12, decimal_places=2)
    discount_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    cgst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    sgst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    igst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    shipping_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_inr = models.DecimalField(max_digits=12, decimal_places=2)
    total_in_words = models.CharField(max_length=255)
    pdf_path = models.CharField(max_length=500, blank=True, default="")
    issued_at = models.DateTimeField(auto_now_add=True)

    objects = ImmutableManager()

    class Meta:
        ordering = ["-issued_at", "-id"]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise PermissionError("Issued invoices are immutable and cannot be edited.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("Issued invoices cannot be deleted.")


class CreditNote(models.Model):
    credit_note_number = models.CharField(max_length=40, unique=True, db_index=True)
    financial_year = models.CharField(max_length=16, db_index=True)
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="credit_notes")
    order_id = models.PositiveBigIntegerField(db_index=True)
    amount_inr = models.DecimalField(max_digits=12, decimal_places=2)
    cgst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    sgst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    igst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    reason = models.CharField(max_length=255)
    pdf_path = models.CharField(max_length=500, blank=True, default="")
    issued_at = models.DateTimeField(auto_now_add=True)

    objects = ImmutableManager()

    class Meta:
        ordering = ["-issued_at", "-id"]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise PermissionError("Issued credit notes are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("Issued credit notes cannot be deleted.")
