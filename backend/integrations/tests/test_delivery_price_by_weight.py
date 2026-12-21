"""Heavier parcels cost more to deliver (PROD-112)."""

from decimal import Decimal

import pytest

from integrations.shipping import delivery_price_for_weight


@pytest.mark.parametrize(
    ("grams", "price"),
    [
        (1, "70.00"),
        (500, "70.00"),
        (501, "99.00"),
        (2000, "99.00"),
        (2001, "149.00"),
        (3000, "149.00"),
        (3001, "189.00"),
        (4000, "189.00"),
        (11000, "469.00"),
    ],
)
def test_price_rises_for_every_started_kilogram_above_3_kg(grams, price):
    assert delivery_price_for_weight(grams) == Decimal(price)


def test_the_price_per_extra_kilogram_is_a_setting(settings):
    settings.DELIVERY_PRICE_PER_EXTRA_KG = "55"
    assert delivery_price_for_weight(5000) == Decimal("259.00")
