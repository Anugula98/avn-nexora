"""Values staff can change elsewhere in Django admin, shown inside published pages.

A policy page then always states the setting that really applies. Only the public views fill them
in; the editor keeps showing the {{name}} itself.
"""

from __future__ import annotations

import re

from django.conf import settings
from django.utils.html import escape

from checkout.sellers import public_company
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


def fill_policy_values(
    body: str, *, html: bool = False, values: dict[str, str] | None = None
) -> str:
    """``html``: the body is HTML, so the values are escaped.

    ``values``: from ``policy_values()``, for a list of pages, so that they are read only once.
    """
    if "{{" in body:
        for name, value in (values or policy_values()).items():
            body = body.replace("{{" + name + "}}", escape(value) if html else value)
    return link_contacts(body) if html else body


def policy_values() -> dict[str, str]:
    policy = get_return_policy()
    charge = policy.warranty_shipping_inr
    company = public_company()
    return {
        "company_name": company["company_name"],
        "legal_name": company["legal_name"],
        "company_email": company["email"],
        "company_phone": company["phone"],
        "company_address": company["address"],
        "support_hours": company["support_hours"],
        "return_window_days": str(policy.return_window_days),
        "upload_retention_days": str(get_storage_settings().completed_upload_retention_days),
        "customer_file_retention_days": str(settings.RETENTION_CUSTOMER_FILE_DAYS),
        "warranty_shipping": (
            f"You pay INR {charge:.2f} for shipping for each warranty claim."
            if charge
            else "We pay the shipping if the warranty covers the fault."
        ),
    }
