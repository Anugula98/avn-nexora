from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import urllib.request
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from django.conf import settings


@dataclass(frozen=True)
class ProviderOrder:
    provider_order_id: str
    amount_paise: int
    currency: str
    receipt: str


@dataclass(frozen=True)
class ProviderRefund:
    provider_refund_id: str
    status: str  # Razorpay: "pending", "processed" or "failed"


@dataclass(frozen=True)
class ProviderPaymentStatus:
    provider_payment_id: str
    status: str
    amount_paise: int
    provider_order_id: str = ""
    currency: str = ""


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
    def refund(
        self, provider_payment_id: str, amount_paise: int, *, idempotency_key: str
    ) -> ProviderRefund:
        """Issue a full or partial refund; return its provider id and initial status.

        Repeating a call with the same `idempotency_key` must never refund twice.
        """

    @abstractmethod
    def fetch_refund(self, provider_refund_id: str) -> ProviderRefund:
        """Fetch a refund's current status (reconciliation when a webhook is missed)."""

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

    def refund(
        self, provider_payment_id: str, amount_paise: int, *, idempotency_key: str
    ) -> ProviderRefund:
        return ProviderRefund(f"rfnd_fake_{uuid.uuid4().hex[:10]}", status="processed")

    def fetch_refund(self, provider_refund_id: str) -> ProviderRefund:
        return ProviderRefund(provider_refund_id, status="processed")

    def fetch_payment(self, provider_payment_id: str) -> ProviderPaymentStatus:
        return self.payments.get(
            provider_payment_id,
            ProviderPaymentStatus(
                provider_payment_id=provider_payment_id,
                status="captured",
                amount_paise=0,
            ),
        )


class RazorpayPaymentProvider(PaymentProvider):
    """Razorpay REST API implementation behind PaymentProvider (no SDK import)."""

    BASE_URL = "https://api.razorpay.com/v1"

    def __init__(
        self,
        key_id: str,
        key_secret: str,
        webhook_secret: str = "",
        timeout_seconds: int = 10,
    ) -> None:
        self.key_id = key_id
        self.key_secret = key_secret
        self.webhook_secret = webhook_secret
        self.timeout_seconds = timeout_seconds

    def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        auth = base64.b64encode(f"{self.key_id}:{self.key_secret}".encode()).decode()
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(  # noqa: S310
            f"{self.BASE_URL}{path}",
            data=data,
            method=method,
            headers={
                "Authorization": f"Basic {auth}",
                "Content-Type": "application/json",
                **(extra_headers or {}),
            },
        )
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:  # noqa: S310
            return json.loads(resp.read().decode("utf-8"))

    def create_order(self, amount_paise: int, currency: str, receipt: str) -> ProviderOrder:
        data = self._request(
            "POST",
            "/orders",
            {"amount": amount_paise, "currency": currency, "receipt": receipt},
        )
        return ProviderOrder(
            provider_order_id=str(data["id"]),
            amount_paise=int(data["amount"]),
            currency=str(data["currency"]),
            receipt=str(data["receipt"]),
        )

    def verify_payment(
        self, provider_order_id: str, provider_payment_id: str, signature: str
    ) -> bool:
        msg = f"{provider_order_id}|{provider_payment_id}".encode()
        expected = hmac.new(self.key_secret.encode(), msg, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)

    def verify_webhook(self, raw_body: bytes, signature: str) -> bool:
        if not self.webhook_secret:  # an empty key would accept a message that anyone can sign
            return False
        expected = hmac.new(self.webhook_secret.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)

    def refund(
        self, provider_payment_id: str, amount_paise: int, *, idempotency_key: str
    ) -> ProviderRefund:
        # Razorpay allows only letters, digits, "-" and "_" in the key, so hash ours. The payment
        # id keeps keys apart when several environments share one Razorpay account.
        key = hashlib.sha256(f"{provider_payment_id}:{idempotency_key}".encode()).hexdigest()[:40]
        data = self._request(
            "POST",
            f"/payments/{provider_payment_id}/refund",
            {"amount": amount_paise},
            {"X-Refund-Idempotency": key},
        )
        return ProviderRefund(str(data["id"]), status=str(data.get("status") or "pending"))

    def fetch_refund(self, provider_refund_id: str) -> ProviderRefund:
        data = self._request("GET", f"/refunds/{provider_refund_id}")
        return ProviderRefund(str(data["id"]), status=str(data.get("status") or "pending"))

    def fetch_payment(self, provider_payment_id: str) -> ProviderPaymentStatus:
        data = self._request("GET", f"/payments/{provider_payment_id}")
        return ProviderPaymentStatus(
            provider_payment_id=str(data["id"]),
            status=str(data["status"]),
            amount_paise=int(data["amount"]),
            provider_order_id=str(data.get("order_id") or ""),
            currency=str(data.get("currency") or ""),
        )


def get_payment_provider() -> PaymentProvider:
    key_id = os.environ.get("RAZORPAY_KEY_ID", "").strip()
    key_secret = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
    if key_id and key_secret:
        return RazorpayPaymentProvider(
            key_id=key_id,
            key_secret=key_secret,
            webhook_secret=os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip(),
        )
    return FakePaymentProvider()


def get_checkout_provider() -> PaymentProvider | None:
    provider = get_payment_provider()
    if getattr(settings, "REQUIRE_RAZORPAY", False):
        return provider if isinstance(provider, RazorpayPaymentProvider) else None
    return provider


__all__ = [
    "Any",
    "FakePaymentProvider",
    "PaymentProvider",
    "ProviderOrder",
    "ProviderPaymentStatus",
    "ProviderRefund",
    "get_payment_provider",
]
