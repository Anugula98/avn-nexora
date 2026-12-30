"""The seller (legal entity) behind orders and invoices. Other apps use these functions."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping
from decimal import Decimal
from html import unescape
from typing import Any

from django.db import IntegrityError, transaction
from django.utils.html import escape

from audit.services import record_audit_event
from checkout.models import Seller, SellerSignature, is_sample_gstin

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
    "legal_name_places",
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
    "complaints_name",
    "complaints_email",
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


def current_seller() -> Seller:
    """The default seller for reading. Not saved when there is none yet."""
    return Seller.objects.filter(is_default=True).first() or Seller()


def hide_legal_name(text: str, seller: Seller, place: str, *, html: bool = False) -> str:
    """``text`` with the company name for the legal name, unless staff chose to show it there.

    "Asha Rao, trading as Asha & Co" and "Asha & Co, run by Asha Rao" become "Asha & Co". The
    name is found as the seller record spells it, in any case and with any spaces, but not inside
    a link or an email address.
    ``html``: the text is HTML, so the names in it are escaped.
    """
    if seller.shows_legal_name(place):
        return text
    return _without_legal_name(text, seller, html=html)


def _without_legal_name(text: str, seller: Seller, *, html: bool = False) -> str:
    legal, company = seller.legal_name.strip(), seller.company_name
    if not text or not legal or legal.casefold() == company.casefold():
        return text

    def pattern(name: str) -> str:
        words = (re.escape(escape(word) if html else word) for word in name.split())
        return r"(?<![\w@./-])" + r"(?:\s|&nbsp;)+".join(words) + r"(?![\w@/]|[.-]\w)"

    own, shown = pattern(legal), pattern(company)
    joined = "|".join(
        (
            rf"{own},?\s+(?:trading|doing\s+business)\s+as\s+{shown}",
            rf"{own}\s*\({shown}\)",
            rf"{shown},?\s+(?:run|owned|operated)\s+by\s+{own}",
            rf"{shown}\s*\((?:(?:run|owned|operated)\s+by\s+)?{own}\)",
            shown,  # a company name can hold the legal name: it stays as it is
            own,
        )
    )
    name = str(escape(company)) if html else company
    found = re.compile(joined, re.IGNORECASE)
    only_company = re.compile(shown, re.IGNORECASE)

    def public(match: re.Match[str]) -> str:
        return match[0] if only_company.fullmatch(match[0]) else name

    # Tags stay as they are: a name can be part of a link.
    parts = re.split(r"(<[^>]+>)", text) if html else [text]
    return "".join(
        part if html and part.startswith("<") else found.sub(public, part)
        for part in parts
    )


def shown_legal_name(seller: Seller, place: str) -> str:
    """The legal name where staff chose to show it, else empty."""
    return seller.legal_name.strip() if seller.shows_legal_name(place) else ""


def legal_name_warnings(
    texts: Mapping[Any, Iterable[str]], *, seller: Seller | None = None
) -> list[str]:
    """What to tell staff who saved a text with the legal name in it. Never stops the saving.

    ``texts``: by the place where customers read them; None where the name is never replaced.
    """
    seller = seller or current_seller()

    def named(text: str) -> bool:
        plain = unescape(re.sub(r"<[^>]+>", " ", text))
        return _without_legal_name(plain, seller) != plain

    warnings = []
    for place, values in texts.items():
        found = [text for text in values if text and named(text)]
        if not found:
            continue
        if place is not None and seller.shows_legal_name(place):
            label = dict(Seller.LEGAL_NAME_PLACES)[place]
            warnings.append(
                "This text contains the seller's legal name. Customers see it, because "
                f'"{label}" is ticked in Sellers, "Show the legal name in".'
            )
        elif place is None or any(
            named(hide_legal_name(text, seller, place, html="<" in text)) for text in found
        ):
            warnings.append(
                "This text contains the seller's legal name, and customers will see it here. "
                "Use the company name if they should not."
            )
        else:
            warnings.append(
                "This text contains the seller's legal name. Customers see the company name "
                "instead."
            )
    return list(dict.fromkeys(warnings))


def maker_text(seller: Seller) -> str:
    """Name and address of the seller as the manufacturer of a product."""
    company = public_company(Seller.PLACE_PRODUCTS, seller=seller)
    legal = company["legal_name"]
    named = legal and legal.casefold() != company["company_name"].casefold()
    name = f"{company['company_name']} ({legal})" if named else company["company_name"]
    return ", ".join(part for part in (name, company["address"]) if part)


def seller_information() -> dict[str, Any]:
    """The Seller information page. Never the PAN or the bank account."""
    seller = current_seller()
    company = public_company(Seller.PLACE_SELLER, seller=seller)
    del company["city"]  # part of the address
    return {
        **company,
        "state": seller.state_name,
        "gst_registered": bool(seller.gstin),
        "complaints_name": seller.complaints_name.strip(),
        "complaints_email": seller.complaints_email,
    }


def public_company(place: str = "", *, seller: Seller | None = None) -> dict[str, str]:
    """The company as customers see it, for pages, policies and emails. Read-only.

    ``place``: where it is read. ``legal_name`` is empty unless staff chose that place.
    """
    seller = seller or current_seller()
    address = ", ".join(
        line.strip(" ,") for line in seller.address.splitlines() if line.strip(" ,")
    )
    return {
        "company_name": seller.company_name,
        "legal_name": shown_legal_name(seller, place),
        "email": seller.contact_email,
        "phone": show_phone(seller.contact_phone),
        "city": seller.city,
        "address": hide_legal_name(address, seller, place),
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


def sample_gstin_takes_money() -> bool:
    """A made-up GSTIN with Razorpay's live keys: customers would pay GST to nobody."""
    key = os.environ.get("RAZORPAY_KEY_ID", "").strip()
    return key.startswith("rzp_live_") and is_sample_gstin(current_seller().gstin)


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
