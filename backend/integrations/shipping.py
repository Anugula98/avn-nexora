from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class ServiceabilityResult:
    serviceable: bool
    reason: str
    estimated_days: int = 0


@dataclass(frozen=True)
class ShippingRateQuote:
    carrier: str
    rate_inr: Decimal
    estimated_days: int


class ShippingProvider(ABC):
    """Abstract interface for shipping & logistics providers."""

    @abstractmethod
    def check_serviceability(self, pin_code: str) -> ServiceabilityResult:
        """Check whether delivery is available to the given PIN code."""

    @abstractmethod
    def get_rates(self, pin_code: str, weight_grams: int) -> list[ShippingRateQuote]:
        """Return available shipping rates for a PIN code and package weight."""

    @abstractmethod
    def create_shipment(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        """Create a shipment and return AWB + label metadata."""

    @abstractmethod
    def track(self, awb: str) -> list[dict[str, str]]:
        """Fetch tracking events for an AWB."""

    @abstractmethod
    def create_return(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        """Create a reverse pickup / return shipment."""


class FakeShippingProvider(ShippingProvider):
    """Deterministic fake shipping provider for tests and local development."""

    UNSERVICEABLE_PINS = {"000000", "999999"}

    def check_serviceability(self, pin_code: str) -> ServiceabilityResult:
        cleaned = pin_code.strip()
        if not re.match(r"^\d{6}$", cleaned):
            return ServiceabilityResult(serviceable=False, reason="PIN code must be 6 digits.")
        if cleaned in self.UNSERVICEABLE_PINS or cleaned.startswith("00"):
            return ServiceabilityResult(
                serviceable=False, reason=f"PIN code {cleaned} is currently unserviceable."
            )
        days = 3 if cleaned.startswith(("56", "40", "11")) else 5
        return ServiceabilityResult(serviceable=True, reason="Serviceable", estimated_days=days)

    def get_rates(self, pin_code: str, weight_grams: int) -> list[ShippingRateQuote]:
        svc = self.check_serviceability(pin_code)
        if not svc.serviceable:
            return []
        base = Decimal("99.00") if weight_grams <= 2000 else Decimal("199.00")
        return [
            ShippingRateQuote(
                carrier="Standard Surface",
                rate_inr=base,
                estimated_days=svc.estimated_days,
            )
        ]

    def create_shipment(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        return {"awb": f"AWB-{order_number}", "courier": "Standard Surface", "label_url": ""}

    def track(self, awb: str) -> list[dict[str, str]]:
        return [{"status": "in_transit", "location": "Bengaluru Hub", "awb": awb}]

    def create_return(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        return {"return_awb": f"RET-{order_number}", "status": "pickup_scheduled"}


def get_shipping_provider() -> ShippingProvider:
    return FakeShippingProvider()
