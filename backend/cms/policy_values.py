"""Values staff can change elsewhere in Django admin, shown inside published pages.

A policy page then always states the setting that really applies. Only the public views fill them
in; the editor keeps showing the {{name}} itself.
"""

from __future__ import annotations

from printing.services import get_storage_settings
from returns.services import get_return_policy


def fill_policy_values(body: str) -> str:
    if "{{" not in body:
        return body
    policy = get_return_policy()
    charge = policy.warranty_shipping_inr
    values = {
        "return_window_days": str(policy.return_window_days),
        "upload_retention_days": str(get_storage_settings().completed_upload_retention_days),
        "warranty_shipping": (
            f"You pay INR {charge:.2f} for shipping for each warranty claim."
            if charge
            else "We pay the shipping if the warranty covers the fault."
        ),
    }
    for name, value in values.items():
        body = body.replace("{{" + name + "}}", value)
    return body
