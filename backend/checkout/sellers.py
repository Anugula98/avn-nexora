"""The seller (legal entity) behind orders and invoices. Other apps use these functions."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction

from audit.services import record_audit_event
from checkout.models import Seller

#: Edited values that must not be copied into the audit log.
PRIVATE_FIELDS = ("bank_details",)
AUDITED_FIELDS = (
    "legal_name",
    "trade_name",
    "gstin",
    "pan",
    "state_name",
    "state_code",
    "address",
    "bank_details",
    "invoice_prefix",
    "credit_note_prefix",
    "invoice_footer",
    "requires_professional_review",
)


def get_default_seller() -> Seller:
    """The seller for new orders; created with placeholder details on first use."""
    seller = Seller.objects.filter(is_default=True).first()
    if seller is not None:
        return seller
    try:
        with transaction.atomic():
            return Seller.objects.create(is_default=True)
    except IntegrityError:  # another request created it first
        return Seller.objects.get(is_default=True)


def charges_gst() -> bool:
    """Whether the shop adds GST: a seller without a GSTIN is not registered and may not (L-75).

    The rates stay in the catalogue. Entering a GSTIN switches GST on again for new orders.
    """
    gstin = Seller.objects.filter(is_default=True).values_list("gstin", flat=True).first()
    return gstin is None or bool(gstin.strip())  # none yet: it is created with a GSTIN


def sales_gst_rate(stored: Decimal, *, gst: bool | None = None) -> Decimal:
    """The GST rate to charge and show for a stored rate. ``gst`` saves the lookup in a list."""
    return stored if (charges_gst() if gst is None else gst) else Decimal("0.00")


def seller_snapshot(seller: Seller) -> dict[str, Any]:
    """What an invoice keeps, so that later edits of the seller never change it."""
    return {
        "seller_id": seller.pk,
        "legal_name": seller.legal_name,
        "trade_name": seller.trade_name,
        "gstin": seller.gstin,
        "pan": seller.pan,
        "state_name": seller.state_name,
        "state_code": seller.state_code,
        "address": seller.address,
        "bank_details": seller.bank_details,
        "invoice_footer": seller.invoice_footer,
        "requires_professional_review": seller.requires_professional_review,
    }


@transaction.atomic
def save_seller(seller: Seller, *, actor: Any) -> Seller:
    """Save an edited seller together with its audit row."""
    before = Seller.objects.select_for_update().get(pk=seller.pk)
    seller.save()
    old: dict[str, Any] = {}
    new: dict[str, Any] = {}
    for name in AUDITED_FIELDS:
        was, now = getattr(before, name), getattr(seller, name)
        if was != now:
            private = name in PRIVATE_FIELDS
            old[name] = "(not logged)" if private else was
            new[name] = "(changed)" if private else now
    if new:
        record_audit_event(
            action="update",
            model_name="checkout.Seller",
            object_id=str(seller.pk),
            actor=actor,
            old_values=old,
            new_values=new,
        )
    return seller
