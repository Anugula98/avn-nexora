from __future__ import annotations

from abc import ABC, abstractmethod


class SMSProvider(ABC):
    """Pluggable SMS provider interface (disabled by default via feature flag)."""

    @abstractmethod
    def send_sms(self, phone: str, message: str) -> str:
        """Send an SMS and return provider message ID."""


class NullSMSProvider(SMSProvider):
    def send_sms(self, phone: str, message: str) -> str:
        return "sms_disabled"


def get_sms_provider() -> SMSProvider:
    return NullSMSProvider()
