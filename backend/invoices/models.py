from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from common.db_constraints import non_negative, positive


class InvoiceCounter(models.Model):
    DOC_INVOICE = "invoice"
    DOC_CREDIT_NOTE = "credit_note"

    DOC_TYPES = [
        (DOC_INVOICE, "Invoice"),
        (DOC_CREDIT_NOTE, "Credit Note"),
    ]

    seller = models.ForeignKey("checkout.Seller", on_delete=models.PROTECT, related_name="+")
    financial_year = models.CharField(max_length=16)
    doc_type = models.CharField(max_length=20, choices=DOC_TYPES)
    prefix = models.CharField(max_length=20, default="AVN-INV")
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("seller", "financial_year", "doc_type")]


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
    # One invoice per order, enforced by the one-to-one unique index.
    order = models.OneToOneField("orders.Order", on_delete=models.PROTECT, related_name="+")
    # Always the order's seller. seller_snapshot keeps the details as they were when issued.
    seller = models.ForeignKey("checkout.Seller", on_delete=models.PROTECT, related_name="+")
    # Invoices outlive user accounts; customer_email + buyer_snapshot keep the record.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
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
        constraints = [
            *non_negative(
                "inv",
                "subtotal_inr",
                "discount_inr",
                "cgst_inr",
                "sgst_inr",
                "igst_inr",
                "tax_inr",
                "shipping_inr",
                "total_inr",
            ),
            models.CheckConstraint(
                condition=Q(tax_inr=F("cgst_inr") + F("sgst_inr") + F("igst_inr")),
                name="inv_tax_equals_gst_split",
            ),
            models.CheckConstraint(
                condition=Q(
                    total_inr=F("subtotal_inr")
                    - F("discount_inr")
                    + F("tax_inr")
                    + F("shipping_inr")
                ),
                name="inv_total_matches_components",
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise PermissionError("Issued invoices are immutable and cannot be edited.")
        if self.seller_id is None:
            from checkout.sellers import get_default_seller
            from orders.models import Order

            # Not self.order: for a missing order the database must do the refusing.
            order = Order.objects.filter(pk=self.order_id).only("seller_id").first()
            self.seller_id = order.seller_id if order else get_default_seller().pk
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("Issued invoices cannot be deleted.")


class CreditNote(models.Model):
    credit_note_number = models.CharField(max_length=40, unique=True, db_index=True)
    financial_year = models.CharField(max_length=16, db_index=True)
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="credit_notes")
    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="+")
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
        # Sum of credit notes per invoice <= invoice total is enforced by a PostgreSQL
        # trigger (see invoices migrations).
        constraints = [
            *positive("cn", "amount_inr"),
            *non_negative("cn", "cgst_inr", "sgst_inr", "igst_inr", "tax_inr"),
            models.CheckConstraint(
                condition=Q(tax_inr=F("cgst_inr") + F("sgst_inr") + F("igst_inr")),
                name="cn_tax_equals_gst_split",
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise PermissionError("Issued credit notes are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("Issued credit notes cannot be deleted.")
