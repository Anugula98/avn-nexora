"""Values staff can change elsewhere in Django admin, shown inside published pages.

A policy page then always states the setting that really applies. Only the public views fill them
in; the editor keeps showing the {{name}} itself.
"""

from __future__ import annotations

from django.utils.html import escape

from checkout.sellers import public_company
from printing.services import get_storage_settings
from returns.services import get_return_policy


def fill_policy_values(body: str, *, html: bool = False) -> str:
    """``html``: the body is HTML, so the values are escaped."""
    if "{{" not in body:
        return body
    policy = get_return_policy()
    charge = policy.warranty_shipping_inr
    company = public_company()
    values = {
        "company_name": company["company_name"],
        "legal_name": company["legal_name"],
        "company_email": company["email"],
        "company_phone": company["phone"],
        "company_address": company["address"],
        "support_hours": company["support_hours"],
        "return_window_days": str(policy.return_window_days),
        "upload_retention_days": str(get_storage_settings().completed_upload_retention_days),
        "warranty_shipping": (
            f"You pay INR {charge:.2f} for shipping for each warranty claim."
            if charge
            else "We pay the shipping if the warranty covers the fault."
        ),
    }
    for name, value in values.items():
        body = body.replace("{{" + name + "}}", escape(value) if html else value)
    return body
