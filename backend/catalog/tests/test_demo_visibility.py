"""Demo products never reach a production storefront, but the e2e stack must show them."""

import pytest
from django.test import override_settings

from catalog.services import public_products
from common.testing import make_variant


@pytest.fixture
def demo_product(db):
    variant = make_variant()
    product = variant.product
    product.is_demo = True
    product.save(update_fields=["is_demo"])
    return product


@override_settings(DEBUG=False)
def test_demo_products_are_hidden_in_production(demo_product):
    assert demo_product not in public_products()


@override_settings(DEBUG=False, SHOW_DEMO_PRODUCTS=True)
def test_e2e_stack_can_show_demo_products_with_debug_off(demo_product):
    assert demo_product in public_products()


@override_settings(DEBUG=True)
def test_development_shows_demo_products(demo_product):
    assert demo_product in public_products()
