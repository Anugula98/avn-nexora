#!/usr/bin/env python
"""
Utility script to verify payment and shipping provider configuration.
Run this to check which providers are currently configured.

Usage:
    cd backend && python verify_providers.py

Output:
    Current provider configuration from environment variables.
"""

import os
import sys

# Add parent directory to path so we can import backend modules
sys.path.insert(0, os.path.dirname(__file__))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

import django  # noqa: E402

django.setup()

from integrations.payment import (  # noqa: E402
    FakePaymentProvider,
    RazorpayPaymentProvider,
    get_payment_provider,
)
from integrations.shipping import (  # noqa: E402
    DelhiveryShippingProvider,
    FakeShippingProvider,
    ShiprocketShippingProvider,
    get_shipping_provider,
)


def print_section(title: str) -> None:
    """Print a formatted section header."""
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}")


def main() -> None:
    """Display current provider configuration."""

    print_section("PAYMENT PROVIDER CONFIGURATION")

    # Check environment variables
    razorpay_key_id = os.environ.get("RAZORPAY_KEY_ID", "").strip()
    razorpay_key_secret = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
    razorpay_webhook_secret = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()

    if razorpay_key_id and razorpay_key_secret:
        print(f"[OK] RAZORPAY_KEY_ID: {razorpay_key_id[:20]}...")
        print(f"[OK] RAZORPAY_KEY_SECRET: {'*' * 20}")
        if razorpay_webhook_secret:
            print(f"[OK] RAZORPAY_WEBHOOK_SECRET: {'*' * 20}")
    else:
        print("[--] RAZORPAY_KEY_ID: (not set)")
        print("[--] RAZORPAY_KEY_SECRET: (not set)")

    # Get provider
    payment_provider = get_payment_provider()
    provider_name = type(payment_provider).__name__

    print(f"\n=> Active Provider: {provider_name}")
    if isinstance(payment_provider, FakePaymentProvider):
        print("  (Using FakePaymentProvider for local testing)")
    elif isinstance(payment_provider, RazorpayPaymentProvider):
        print("  (Using RazorpayPaymentProvider - real Razorpay API)")

    print_section("SHIPPING PROVIDER CONFIGURATION")

    # Check environment variables
    delivery_provider = os.environ.get("DELIVERY_PROVIDER", "fake").lower().strip()

    print(f"DELIVERY_PROVIDER: {delivery_provider}")

    if delivery_provider == "delhivery":
        delhivery_api_key = os.environ.get("DELHIVERY_API_KEY", "").strip()
        if delhivery_api_key:
            print(f"[OK] DELHIVERY_API_KEY: {delhivery_api_key[:20]}...")
        else:
            print("[--] DELHIVERY_API_KEY: (not set - will fall back to FakeShippingProvider)")
    elif delivery_provider == "shiprocket":
        shiprocket_email = os.environ.get("SHIPROCKET_EMAIL", "").strip()
        shiprocket_password = os.environ.get("SHIPROCKET_PASSWORD", "").strip()
        if shiprocket_email and shiprocket_password:
            print(f"[OK] SHIPROCKET_EMAIL: {shiprocket_email}")
            print(f"[OK] SHIPROCKET_PASSWORD: {'*' * 20}")
        else:
            print(
                "[--] SHIPROCKET credentials not fully set - will fall back to FakeShippingProvider"
            )
    else:
        print("  (Explicit fake provider or unknown setting)")

    # Get provider
    shipping_provider = get_shipping_provider()
    provider_name = type(shipping_provider).__name__

    print(f"\n=> Active Provider: {provider_name}")
    if isinstance(shipping_provider, FakeShippingProvider):
        print("  (Using FakeShippingProvider for local testing)")
    elif isinstance(shipping_provider, DelhiveryShippingProvider):
        print("  (Using DelhiveryShippingProvider - real Delhivery API)")
    elif isinstance(shipping_provider, ShiprocketShippingProvider):
        print("  (Using ShiprocketShippingProvider - real Shiprocket API)")

    print_section("CONFIGURATION SCENARIOS")

    scenarios = [
        ("Pure Development", "fake", "", "FakePaymentProvider", "FakeShippingProvider"),
        (
            "Payment Testing",
            "fake",
            "rzp_test_xxx",
            "RazorpayPaymentProvider",
            "FakeShippingProvider",
        ),
        (
            "Shipping Testing",
            "delhivery",
            "",
            "FakePaymentProvider",
            "DelhiveryShippingProvider",
        ),
        (
            "Full Integration",
            "delhivery",
            "rzp_test_xxx",
            "RazorpayPaymentProvider",
            "DelhiveryShippingProvider",
        ),
    ]

    print("\nSupported configurations:")
    for scenario, delivery, razorpay, payment, shipping in scenarios:
        print(f"\n  o {scenario}")
        print(f"    - DELIVERY_PROVIDER={delivery}")
        if razorpay:
            print(f"    - RAZORPAY_KEY_ID={razorpay}")
        else:
            print("    - RAZORPAY_KEY_ID=(not set)")
        print(f"    - Expects: {payment} + {shipping}")

    print_section("NEXT STEPS")

    if isinstance(payment_provider, FakePaymentProvider) and isinstance(
        shipping_provider, FakeShippingProvider
    ):
        print("""
[OK] Current setup: Pure local development (fastest)
  -> Payments and shipping are mocked
  -> No external credentials needed
  -> Ready to test immediately

If you want to test with real providers:
  1. For Razorpay Sandbox:
     - Get credentials from https://dashboard.razorpay.com/
     - Add RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET to .env
     - Use test card: 4111 1111 1111 1111 / 12/27 / 123

  2. For Delhivery:
     - Get API key from https://www.delhivery.com/parcel-panel/
     - Add DELIVERY_PROVIDER=delhivery and DELHIVERY_API_KEY to .env
     - Try PIN codes: 110001 (Delhi), 400001 (Mumbai)
        """)
    elif isinstance(payment_provider, RazorpayPaymentProvider):
        print(f"""
[OK] Razorpay configured for testing
  -> Using Razorpay Sandbox API
  -> Ready to test payment flow

Shipping: {type(shipping_provider).__name__}
        """)
    elif isinstance(shipping_provider, DelhiveryShippingProvider):
        print(f"""
[OK] Delhivery configured for testing
  -> Using Delhivery API
  -> Ready to test shipping flow

Payment: {type(payment_provider).__name__}
        """)

    print_section("CONFIGURATION HELP")

    print("""
See documentation:
  - Quick Reference: docs/QUICK_TESTING_REFERENCE.md
  - Full Guide: docs/LOCAL_TESTING_GUIDE.md
  - Provider Config: docs/PROVIDER_CONFIGURATION_SUMMARY.md

Run tests:
  $ pytest backend/integrations/tests/test_provider_selection.py -v

View logs:
  $ docker-compose logs -f backend | grep -E "(payments|shipping)"
    """)

    print_section("END OF REPORT")
    print()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
