"""Where the shop delivers (Django admin, Delivery areas)."""

from __future__ import annotations

from shipping.models import DeliveryArea


def delivery_area_problem(pin_code: str) -> str:
    """Why we do not deliver to this PIN code, or "". No active area means no limit of ours."""
    prefixes = list(
        DeliveryArea.objects.filter(is_active=True).values_list("pin_prefix", flat=True)
    )
    pin = pin_code.strip()
    if not prefixes or pin.startswith(tuple(prefixes)):
        return ""
    return f"We do not deliver to PIN code {pin} yet."
