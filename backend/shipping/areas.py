"""Where the shop delivers, and from when for free (Django admin, Delivery areas and settings)."""

from __future__ import annotations

from decimal import Decimal

from shipping.models import DeliveryArea, DeliverySettings


def delivery_area_problem(pin_code: str) -> str:
    """Why we do not deliver to this PIN code, or "". No active area means no limit of ours."""
    prefixes = list(
        DeliveryArea.objects.filter(is_active=True).values_list("pin_prefix", flat=True)
    )
    pin = pin_code.strip()
    if not prefixes or pin.startswith(tuple(prefixes)):
        return ""
    return f"We do not deliver to PIN code {pin} yet."


def free_delivery_from() -> Decimal | None:
    """From which value of the products delivery is free; None when it never is."""
    row = DeliverySettings.objects.order_by("pk").values_list("free_from_inr", flat=True).first()
    return row or None
