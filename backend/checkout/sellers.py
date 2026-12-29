"""The seller (legal entity) behind orders and invoices. Other apps use these functions."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction

from audit.services import record_audit_event
from checkout.models import Seller, SellerSignature

#: Edited values that must not be copied into the audit log.
PRIVATE_FIELDS = (
    "bank_ifsc",
    "bank_name",
    "bank_city",
    "bank_branch",
    "bank_account_name",
    "bank_account_number",
    "bank_account_type",
    "bank_effective_date",
    "bank_details",
)
AUDITED_FIELDS = (
    "legal_name",
    "trade_name",
    "gstin",
    "pan",
    "state_name",
    "state_code",
    "address",
    "city",
    "contact_email",
    "order_alert_emails",
    "contact_phone",
    "support_hours",
    *PRIVATE_FIELDS,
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


def seller_overview() -> dict[str, Any]:
    """For the seller dashboard: who sells, the GST choice and which details are still missing.

    Bank details and the PAN are not returned, only whether they are filled in.
    """
    from checkout.checks import _placeholders  # the same list as the start-up warning

    seller = get_default_seller()
    return {
        "pk": seller.pk,
        "company_name": seller.company_name,
        "email": seller.contact_email,
        "phone": seller.contact_phone,
        "legal_name": seller.legal_name,
        "trade_name": seller.trade_name,
        "registered": bool(seller.gstin),
        "gstin": seller.gstin,
        "has_pan": bool(seller.pan),
        "has_bank_details": bool(seller.bank_details.strip()),
        "state": seller.state_name,
        "missing": [name.replace("_", " ") for name in _placeholders()],
    }


def show_phone(value: str) -> str:
    """An Indian number as people read it: +91 98765 43210. Any other number stays as typed."""
    digits = re.sub(r"\D", "", value)
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10 and digits[0] in "6789":
        digits = f"91{digits}"
    if len(digits) == 12 and digits.startswith("91"):
        return f"+91 {digits[2:7]} {digits[7:]}"
    return value.strip()


def public_company() -> dict[str, str]:
    """The company as customers see it, for pages, policies and emails. Read-only."""
    seller = Seller.objects.filter(is_default=True).first() or Seller()
    return {
        "company_name": seller.company_name,
        "legal_name": seller.legal_name,
        "email": seller.contact_email,
        "phone": show_phone(seller.contact_phone),
        "city": seller.city,
        "address": ", ".join(
            line.strip(" ,") for line in seller.address.splitlines() if line.strip(" ,")
        ),
        "gstin": seller.gstin,
        "support_hours": seller.support_hours,
    }


def order_alert_recipients() -> list[str]:
    """Who hears about a new order: the addresses in the seller's details, or its contact email."""
    seller = Seller.objects.filter(is_default=True).first()
    if seller is None:
        return []
    chosen = [part.strip() for part in seller.order_alert_emails.split(",") if part.strip()]
    return list(dict.fromkeys(chosen)) or [seller.contact_email]


def charges_gst() -> bool:
    """Whether the shop adds GST: a seller without a GSTIN is not registered and may not (L-75).

    The rates stay in the catalogue. Entering a GSTIN switches GST on again for new orders.
    """
    gstin = Seller.objects.filter(is_default=True).values_list("gstin", flat=True).first()
    return bool(gstin and gstin.strip())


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
        "contact_email": seller.contact_email,
        "contact_phone": seller.contact_phone,
        "bank_details": seller.bank_details,
        "invoice_footer": seller.invoice_footer,
        "signature_id": seller.signature_id,
        "requires_professional_review": seller.requires_professional_review,
    }


def signature_image(signature_id: int | None) -> bytes | None:
    """The PNG that an invoice with this signature shows."""
    if signature_id is None:
        return None
    row = SellerSignature.objects.filter(pk=signature_id).first()
    return bytes(row.image) if row else None


@transaction.atomic
def save_seller(seller: Seller, *, actor: Any) -> Seller:
    """Save an edited seller together with its audit row."""
    before = Seller.objects.select_for_update().get(pk=seller.pk)
    seller.save()
    old: dict[str, Any] = {}
    new: dict[str, Any] = {}
    for name in (*AUDITED_FIELDS, "signature_id"):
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
