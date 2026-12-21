"""A missing webhook secret is named at start-up (PROD-088)."""

import pytest

from common.checks import check_webhook_secret


@pytest.mark.parametrize(
    ("key", "secret", "found"),
    [
        ("rzp_live_x", "", ["avn.E005"]),
        ("rzp_test_x", " ", ["avn.W008"]),
        ("rzp_live_x", "s", []),
        ("", "", []),
    ],
)
def test_a_missing_webhook_secret_is_named(key, secret, found, settings, monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", key)
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", secret)
    settings.REQUIRE_RAZORPAY = True
    assert [problem.id for problem in check_webhook_secret(None)] == found
    settings.REQUIRE_RAZORPAY = False
    assert check_webhook_secret(None) == []
