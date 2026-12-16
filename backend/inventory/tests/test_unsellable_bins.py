"""Stock in a bin marked "not sellable" is not offered or sold (L-49)."""

import pytest
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient

from common.testing import make_variant
from inventory.models import InventoryLevel, Warehouse, WarehouseLocation
from inventory.services import (
    commit_reservation,
    get_available_to_sell,
    get_in_stock_variant_ids,
    get_stock_status_map,
    reserve_stock,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def variant_id():
    variant = make_variant()
    wh = Warehouse.objects.create(
        name="W", code="BINS", city="BLR", state="Karnataka", pin_code="560001"
    )
    bad = WarehouseLocation.objects.create(warehouse=wh, code="Q1", name="Bad", is_sellable=False)
    good = WarehouseLocation.objects.create(warehouse=wh, code="A1", name="Good")
    for loc, qty in ((bad, 50), (good, 2)):
        InventoryLevel.objects.create(
            variant_id=variant.pk, warehouse=wh, warehouse_location=loc, quantity_on_hand=qty
        )
    return variant.pk


def test_the_shop_counts_sellable_bins_only(variant_id):
    assert get_available_to_sell(variant_id) == 2
    assert get_stock_status_map([variant_id])[variant_id]["available"] == 2
    InventoryLevel.objects.filter(warehouse_location__code="A1").update(quantity_on_hand=0)
    assert variant_id not in get_in_stock_variant_ids()
    res = APIClient().get(f"/api/v1/inventory/availability/{variant_id}/")
    assert res.status_code == 200 and res.json()["in_stock"] is False


def test_unsellable_stock_is_neither_reserved_nor_sold(variant_id):
    with pytest.raises(ValidationError):
        reserve_stock(variant_id=variant_id, owner_key="c1", quantity=3)
    with pytest.raises(ValidationError):
        commit_reservation(owner_key="c2", variant_id=variant_id, quantity=3, reference_id="O1")
    reserve_stock(variant_id=variant_id, owner_key="c1", quantity=2)
    level = InventoryLevel.objects.get(warehouse_location__code="Q1")
    assert level.quantity_reserved == 0


def test_stock_without_a_bin_is_still_sold(variant_id):
    wh = Warehouse.objects.get(code="BINS")
    InventoryLevel.objects.create(variant_id=variant_id, warehouse=wh, quantity_on_hand=5)
    assert get_available_to_sell(variant_id) == 7
