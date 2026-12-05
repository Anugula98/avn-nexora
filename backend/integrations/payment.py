from __future__ import annotations

import hashlib
import hmac
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProviderOrder:
    provider_order_id: str
    amount_paise: int
    currency: str
    receipt: str


@dataclass(frozen=True)
class ProviderPaymentStatus:
    provider_payment_id: str
    status: str
    amount_paise: int


class PaymentProvider(ABC):
    """Abstract interface for payment gateways (business code never imports vendor SDKs)."""

    @abstractmethod
    def create_order(self, amount_paise: int, currency: str, receipt: str) -> ProviderOrder:
        """Create a payment order on the provider."""

    @abstractmethod
    def verify_payment(
        self, provider_order_id: str, provider_payment_id: str, signature: str
    ) -> bool:
        """Verify client payment callback signature."""

    @abstractmethod
    def verify_webhook(self, raw_body: bytes, signature: str) -> bool:
        """Verify webhook payload HMAC signature."""

    @abstractmethod
    def refund(self, provider_payment_id: str, amount_paise: int) -> str:
        """Issue a full or partial refund and return provider refund ID."""

    @abstractmethod
    def fetch_payment(self, provider_payment_id: str) -> ProviderPaymentStatus:
        """Fetch current payment status from provider for reconciliation."""


class FakePaymentProvider(PaymentProvider):
    """In-memory deterministic fake payment provider for tests and local dev."""

    def __init__(self, secret: str = "fake_test_secret") -> None:  # noqa: S107
        self.secret = secret
        self.payments: dict[str, ProviderPaymentStatus] = {}

    def create_order(self, amount_paise: int, currency: str, receipt: str) -> ProviderOrder:
        return ProviderOrder(
            provider_order_id=f"order_fake_{uuid.uuid4().hex[:12]}",
            amount_paise=amount_paise,
            currency=currency,
            receipt=receipt,
        )

    def sign_payment(self, provider_order_id: str, provider_payment_id: str) -> str:
        msg = f"{provider_order_id}|{provider_payment_id}".encode()
        return hmac.new(self.secret.encode(), msg, hashlib.sha256).hexdigest()

    def verify_payment(
        self, provider_order_id: str, provider_payment_id: str, signature: str
    ) -> bool:
        expected = self.sign_payment(provider_order_id, provider_payment_id)
        return hmac.compare_digest(expected, signature)

    def verify_webhook(self, raw_body: bytes, signature: str) -> bool:
        expected = hmac.new(self.secret.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)

    def refund(self, provider_payment_id: str, amount_paise: int) -> str:
        return f"rfnd_fake_{uuid.uuid4().hex[:10]}"

    def fetch_payment(self, provider_payment_id: str) -> ProviderPaymentStatus:
        return self.payments.get(
            provider_payment_id,
            ProviderPaymentStatus(
                provider_payment_id=provider_payment_id,
                status="captured",
                amount_paise=0,
            ),
        )


def get_payment_provider() -> PaymentProvider:
    return FakePaymentProvider()


__all__ = [
    "Any",
    "FakePaymentProvider",
    "PaymentProvider",
    "ProviderOrder",
    "ProviderPaymentStatus",
    "get_payment_provider",
]
