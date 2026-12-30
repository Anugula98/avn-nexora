"""Values staff can change elsewhere in Django admin, shown inside published pages.

A policy page then always states the setting that really applies. Only the public views fill them
in; the editor keeps showing the {{name}} itself.
"""

from __future__ import annotations

import re

from django.conf import settings
from django.utils.html import escape

from checkout.models import Seller
from checkout.sellers import current_seller, hide_legal_name, public_company
from printing.services import get_storage_settings
from returns.services import get_return_policy

EMAIL_OR_PHONE = re.compile(
    r"(?P<email>[\w.+-]+@[\w-]+(?:\.[\w-]+)+)|(?P<phone>\+91[ -]?\d{5}[ -]?\d{5}\b)"
)


def _contact_link(found: re.Match[str]) -> str:
    text = found[0]
    if found["email"]:
        return f'<a href="mailto:{text}">{text}</a>'
    return f'<a href="tel:+{re.sub(r"[^0-9]", "", text)}">{text}</a>'


def link_contacts(html: str) -> str:
    """Email addresses and Indian phone numbers in a page become links, except inside a link."""
    parts, inside = [], 0
    for part in re.split(r"(<[^>]+>)", html):
        if part.startswith("<"):
            name = part[1:].lstrip("/").split(None, 1)[0].rstrip(">").lower()
            if name == "a":
                inside += -1 if part.startswith("</") else 1
        elif not inside:
            part = EMAIL_OR_PHONE.sub(_contact_link, part)
        parts.append(part)
    return "".join(parts)


class PolicyValues(dict[str, str]):
    """The values by name, with the seller they come from."""

    seller: Seller


def fill_policy_values(
    body: str,
    *,
    html: bool = False,
    values: PolicyValues | None = None,
    place: str = Seller.PLACE_POLICIES,
) -> str:
    """The text as customers read it. The legal name shows only where the seller allows it.

    ``html``: the body is HTML, so the values are escaped.

    ``values``: from ``policy_values()``, for a list of pages, so that they are read only once.
    """
    if "{{" in body:
        values = values or policy_values()
        for name, value in values.items():
            body = body.replace("{{" + name + "}}", escape(value) if html else value)
    if body:
        seller = values.seller if values else current_seller()
        body = hide_legal_name(body, seller, place, html=html)
    return link_contacts(body) if html else body


def policy_values() -> PolicyValues:
    policy = get_return_policy()
    charge = policy.warranty_shipping_inr
    seller = current_seller()
    company = public_company(Seller.PLACE_POLICIES, seller=seller)
    values = PolicyValues({
        "company_name": company["company_name"],
        # As it is: fill_policy_values hides it afterwards, together with "run by" around it.
        "legal_name": seller.legal_name,
        "company_email": company["email"],
        "company_phone": company["phone"],
        "company_address": company["address"],
        "support_hours": company["support_hours"],
        "complaints_name": seller.complaints_name.strip() or company["company_name"],
        "complaints_email": seller.complaints_email or company["email"],
        # These follow the GSTIN: entering it changes the policy pages too.
        "gst_statement": (
            f"We are registered for GST (GSTIN {seller.gstin}). Prices for private buyers "
            "include GST."
            if seller.gstin
            else "We are not registered for GST, so we do not charge it."
        ),
        "gst_delivery_statement": "The charge we show includes GST." if seller.gstin else "",
        "return_window_days": str(policy.return_window_days),
        "upload_retention_days": str(get_storage_settings().completed_upload_retention_days),
        "customer_file_retention_days": str(settings.RETENTION_CUSTOMER_FILE_DAYS),
        "warranty_shipping": (
            f"You pay INR {charge:.2f} for shipping for each warranty claim."
            if charge
            else "We pay the shipping if the warranty covers the fault."
        ),
    })
    values.seller = seller
    return values
