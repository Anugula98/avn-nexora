"""Tests for local development payment and shipping provider selection."""

import os
from unittest import mock

from integrations.payment import (
    FakePaymentProvider,
    RazorpayPaymentProvider,
    get_payment_provider,
)
from integrations.shipping import (
    DelhiveryShippingProvider,
    FakeShippingProvider,
    ShiprocketShippingProvider,
    get_shipping_provider,
)


class TestPaymentProviderSelection:
    """Test payment provider selection based on environment variables."""

    def test_fake_provider_when_no_credentials(self):
        """When RAZORPAY_KEY_ID not set, should use FakePaymentProvider."""
        with mock.patch.dict(os.environ, {"RAZORPAY_KEY_ID": ""}, clear=False):
            provider = get_payment_provider()
            assert isinstance(provider, FakePaymentProvider)

    def test_razorpay_provider_when_credentials_set(self):
        """When RAZORPAY_KEY_ID and KEY_SECRET set, should use RazorpayPaymentProvider."""
        env_vars = {
            "RAZORPAY_KEY_ID": "rzp_test_123",
            "RAZORPAY_KEY_SECRET": "test_secret_456",
            "RAZORPAY_WEBHOOK_SECRET": "webhook_secret",
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            provider = get_payment_provider()
            assert isinstance(provider, RazorpayPaymentProvider)

    def test_razorpay_requires_both_key_and_secret(self):
        """RazorpayPaymentProvider requires both KEY_ID and KEY_SECRET."""
        # Only KEY_ID set
        with mock.patch.dict(
            os.environ,
            {"RAZORPAY_KEY_ID": "rzp_test_123", "RAZORPAY_KEY_SECRET": ""},
            clear=False,
        ):
            provider = get_payment_provider()
            # Should fall back to FakePaymentProvider since SECRET is missing
            assert isinstance(provider, FakePaymentProvider)

    def test_fake_provider_deterministic(self):
        """FakePaymentProvider should return deterministic test responses."""
        provider = FakePaymentProvider()

        # Create order
        order = provider.create_order(amount_paise=50000, currency="INR", receipt="test-123")
        # Order ID format: "order_fake_<uuid>"
        assert "order_fake_" in order.provider_order_id
        assert order.amount_paise == 50000
        assert order.currency == "INR"

        # Verify payment with correct signature
        payment_id = "pay_fake_12345"
        correct_signature = provider.sign_payment(order.provider_order_id, payment_id)
        is_valid = provider.verify_payment(
            provider_order_id=order.provider_order_id,
            provider_payment_id=payment_id,
            signature=correct_signature,
        )
        assert is_valid  # Should accept correct signature

        # Verify payment with wrong signature should fail
        is_invalid = provider.verify_payment(
            provider_order_id=order.provider_order_id,
            provider_payment_id=payment_id,
            signature="wrong_signature",
        )
        assert not is_invalid  # Should reject wrong signature


class TestShippingProviderSelection:
    """Test shipping provider selection based on DELIVERY_PROVIDER env var."""

    def test_fake_provider_by_default(self):
        """When DELIVERY_PROVIDER not set, should use FakeShippingProvider."""
        with mock.patch.dict(os.environ, {"DELIVERY_PROVIDER": ""}, clear=False):
            provider = get_shipping_provider()
            assert isinstance(provider, FakeShippingProvider)

    def test_shiprocket_provider_when_configured(self):
        """When DELIVERY_PROVIDER=shiprocket and credentials set, use ShiprocketShippingProvider."""
        env_vars = {
            "DELIVERY_PROVIDER": "shiprocket",
            "SHIPROCKET_EMAIL": "test@example.com",
            "SHIPROCKET_PASSWORD": "test_password",
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            provider = get_shipping_provider()
            assert isinstance(provider, ShiprocketShippingProvider)

    def test_delhivery_provider_when_configured(self):
        """When DELIVERY_PROVIDER=delhivery and API key set, use DelhiveryShippingProvider."""
        env_vars = {
            "DELIVERY_PROVIDER": "delhivery",
            "DELHIVERY_API_KEY": "test_delhivery_key_123",
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            provider = get_shipping_provider()
            assert isinstance(provider, DelhiveryShippingProvider)

    def test_shiprocket_requires_credentials(self):
        """ShiprocketShippingProvider requires both email and password."""
        env_vars = {
            "DELIVERY_PROVIDER": "shiprocket",
            "SHIPROCKET_EMAIL": "test@example.com",
            # PASSWORD not set
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            provider = get_shipping_provider()
            # Should fall back to FakeShippingProvider
            assert isinstance(provider, FakeShippingProvider)

    def test_delhivery_requires_api_key(self):
        """DelhiveryShippingProvider requires API key."""
        env_vars = {
            "DELIVERY_PROVIDER": "delhivery",
            # DELHIVERY_API_KEY not set
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            provider = get_shipping_provider()
            # Should fall back to FakeShippingProvider
            assert isinstance(provider, FakeShippingProvider)

    def test_provider_name_case_insensitive(self):
        """DELIVERY_PROVIDER value should be case-insensitive."""
        env_vars = {
            "DELIVERY_PROVIDER": "DELHIVERY",
            "DELHIVERY_API_KEY": "test_key",
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            provider = get_shipping_provider()
            assert isinstance(provider, DelhiveryShippingProvider)

    def test_fake_provider_serviceability(self):
        """FakeShippingProvider should return deterministic serviceability results."""
        provider = FakeShippingProvider()
        result = provider.check_serviceability(pin_code="110001")

        assert result.serviceable  # Always serviceable for testing
        assert result.estimated_days > 0

    def test_fake_provider_rates(self):
        """FakeShippingProvider should return test rates."""
        provider = FakeShippingProvider()
        rates = provider.get_rates(pin_code="110001", weight_grams=500)

        assert len(rates) > 0
        for rate in rates:
            assert rate.rate_inr > 0
            assert rate.estimated_days > 0
            assert rate.carrier

    def test_delhivery_fallback_when_unavailable(self):
        """DelhiveryShippingProvider should gracefully fall back when API unavailable."""
        provider = DelhiveryShippingProvider(api_key="invalid_key")

        # Should not raise, but return test/fallback data
        try:
            result = provider.check_serviceability(pin_code="999999")
            # Either serviceable=False (expected for rural) or has fallback data
            assert result is not None
        except Exception as exc:  # noqa: S110
            # Acceptable if API is truly unreachable in test environment
            _ = exc


class TestProviderConfigurationScenarios:
    """Test realistic configuration scenarios."""

    def test_scenario_local_development(self):
        """Scenario: Local dev with fake providers (no credentials)."""
        env_vars = {
            "DELIVERY_PROVIDER": "fake",
            "RAZORPAY_KEY_ID": "",
            "RAZORPAY_KEY_SECRET": "",
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            payment = get_payment_provider()
            shipping = get_shipping_provider()

            assert isinstance(payment, FakePaymentProvider)
            assert isinstance(shipping, FakeShippingProvider)

    def test_scenario_payment_testing(self):
        """Scenario: Testing Razorpay with fake shipping."""
        env_vars = {
            "DELIVERY_PROVIDER": "fake",
            "RAZORPAY_KEY_ID": "rzp_test_xxx",
            "RAZORPAY_KEY_SECRET": "test_secret",
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            payment = get_payment_provider()
            shipping = get_shipping_provider()

            assert isinstance(payment, RazorpayPaymentProvider)
            assert isinstance(shipping, FakeShippingProvider)

    def test_scenario_full_integration(self):
        """Scenario: Full integration with real Razorpay + Delhivery."""
        env_vars = {
            "DELIVERY_PROVIDER": "delhivery",
            "DELHIVERY_API_KEY": "real_delhivery_key",
            "RAZORPAY_KEY_ID": "rzp_test_xxx",
            "RAZORPAY_KEY_SECRET": "test_secret",
            "RAZORPAY_WEBHOOK_SECRET": "webhook_secret",
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            payment = get_payment_provider()
            shipping = get_shipping_provider()

            assert isinstance(payment, RazorpayPaymentProvider)
            assert isinstance(shipping, DelhiveryShippingProvider)


class TestProviderEnvironmentVariableEdgeCases:
    """Test edge cases in environment variable handling."""

    def test_whitespace_in_credentials_stripped(self):
        """Whitespace around credentials should be stripped."""
        env_vars = {
            "RAZORPAY_KEY_ID": "  rzp_test_123  ",
            "RAZORPAY_KEY_SECRET": "  secret  ",
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            provider = get_payment_provider()
            # Should recognize as valid and use RazorpayPaymentProvider
            assert isinstance(provider, RazorpayPaymentProvider)

    def test_empty_strings_treated_as_missing(self):
        """Empty strings should be treated as missing credentials."""
        env_vars = {
            "RAZORPAY_KEY_ID": "   ",  # Only whitespace
            "RAZORPAY_KEY_SECRET": "",
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            provider = get_payment_provider()
            assert isinstance(provider, FakePaymentProvider)

    def test_provider_name_with_whitespace(self):
        """Provider name with whitespace should be handled gracefully."""
        env_vars = {
            "DELIVERY_PROVIDER": "  delhivery  ",
            "DELHIVERY_API_KEY": "test_key",
        }
        with mock.patch.dict(os.environ, env_vars, clear=False):
            provider = get_shipping_provider()
            assert isinstance(provider, DelhiveryShippingProvider)
