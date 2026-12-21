"""Price lists, tiers and tax mappings stay off the menu while checkout ignores them (PROD-093)."""

from __future__ import annotations

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory
from django.urls import reverse

from pricing.models import PriceList, PriceListItem, QuantityPriceTier
from tax.models import ProductTaxMapping, TaxRate, VariantTaxMapping

pytestmark = pytest.mark.django_db
HIDDEN = [PriceList, PriceListItem, QuantityPriceTier, ProductTaxMapping, VariantTaxMapping]


@pytest.fixture
def boss():
    return get_user_model().objects.create_superuser(email="boss@demo.invalid", password=None)


def _request(user):
    request = RequestFactory().get("/admin/")
    request.user = user
    return request


@pytest.mark.parametrize("shown", [False, True])
def test_the_screens_leave_the_menu_and_come_back_with_the_setting(boss, settings, shown):
    settings.SHOW_UNCONNECTED_PRICE_SCREENS = shown
    for model in HIDDEN:
        assert admin.site._registry[model].has_module_permission(_request(boss)) is shown
    assert admin.site._registry[TaxRate].has_module_permission(_request(boss)) is True


def test_hidden_screens_keep_their_rows_and_still_open_by_address(boss, settings):
    settings.SHOW_UNCONNECTED_PRICE_SCREENS = False
    client = Client()
    client.force_login(boss)
    session = client.session
    session["two_step"] = "done"
    session.save()
    home = client.get(reverse("admin:index")).content
    assert reverse("admin:pricing_pricelist_changelist").encode() not in home
    assert reverse("admin:tax_taxrate_changelist").encode() in home
    assert client.get(reverse("admin:pricing_pricelist_changelist")).status_code == 200
