"""A recount sheet sets real totals; the ledger gets the differences."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from inventory.models import InventoryAdjustment, InventoryMovement, WarehouseLocation
from inventory.services import adjust_stock, get_available_to_sell, reserve_stock
from inventory.tests.test_stock_paths import (
    _admin,
    _warehouse,
    assert_stock_agrees,
    make_variant,
    one_movement,
)
from inventory.wms_csv import import_wms_csv_text
from inventory.wms_services import record_opening_stock

pytestmark = pytest.mark.django_db

URL = "/admin/inventory/inventoryadjustment/"


def _recount(sku: str, counted: object, ref: str = "r1", warehouse: str = "SP-1"):
    head = "variant_sku,counted_quantity,warehouse_code,count_ref\n"
    return import_wms_csv_text("stock_recount", f"{head}{sku},{counted},{warehouse},{ref}\n")


@pytest.mark.parametrize(("counted", "change"), [(12, -88), (130, 30), (0, -100)])
def test_the_difference_is_recorded(counted: int, change: int) -> None:
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=100)
    with one_movement(variant.pk, "adjustment_in" if change > 0 else "adjustment_out", change):
        assert _recount(variant.sku, counted) == (1, [])
    assert get_available_to_sell(variant.pk) == counted


def test_the_total_covers_every_bin() -> None:
    variant, wh = make_variant(), _warehouse()
    location = WarehouseLocation.objects.create(warehouse=wh, code="FIL", name="FIL")
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=20)
    record_opening_stock(
        variant_id=variant.pk, warehouse=wh, location=location, quantity=100, idempotency_key="o"
    )
    assert _recount(variant.sku, 7) == (1, [])
    assert get_available_to_sell(variant.pk) == 7
    assert_stock_agrees(variant.pk)


def test_uploading_the_sheet_again_after_a_sale_changes_nothing() -> None:
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=100)
    _recount(variant.sku, 12)
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=-2)
    before = InventoryMovement.objects.count()
    assert _recount(variant.sku, 12) == (1, [])
    assert get_available_to_sell(variant.pk) == 10
    assert InventoryMovement.objects.count() == before
    imported, errors = _recount(variant.sku, 15)
    assert imported == 0 and "already saved as 12" in errors[0]
    assert _recount(variant.sku, 15, ref="r2") == (1, [])
    assert get_available_to_sell(variant.pk) == 15


def test_a_count_that_matches_still_applies_only_once() -> None:
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=12)
    assert _recount(variant.sku, 12) == (1, [])
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=-2)
    _recount(variant.sku, 12)
    assert get_available_to_sell(variant.pk) == 10


def test_stock_held_by_carts_is_kept() -> None:
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=100)
    reserve_stock(variant_id=variant.pk, owner_key="session:x", quantity=3)
    imported, errors = _recount(variant.sku, 2)
    assert imported == 0 and "3 are held" in errors[0]
    assert _recount(variant.sku, 5) == (1, [])
    assert get_available_to_sell(variant.pk) == 2
    assert_stock_agrees(variant.pk)


def test_bad_rows_are_refused_and_blank_ones_skipped() -> None:
    variant, wh = make_variant(), _warehouse()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=100)
    assert _recount(variant.sku, "") == (0, [])
    assert _recount(variant.sku, "5.0") == (1, [])  # how Excel may save a whole number
    for counted, ref, message in (
        ("2.5", "r2", "whole number"),
        ("-1", "r2", "negative"),
        ("many", "r2", "Invalid"),
        ("4", "", "count_ref"),
    ):
        imported, errors = _recount(variant.sku, counted, ref)
        assert imported == 0 and message in errors[0]
    assert "Unknown variant_sku" in _recount("NOPE", 1)[1][0]
    wrong_sheet = f"variant_sku,quantity_on_hand,warehouse_code\n{variant.sku},9,SP-1\n"
    assert "recount sheet" in import_wms_csv_text("stock_recount", wrong_sheet)[1][0]
    assert get_available_to_sell(variant.pk) == 5


def test_staff_upload_it_while_the_warehouse_is_off(client: Client) -> None:
    variant, wh, staff = make_variant(), _warehouse(), _admin()
    adjust_stock(variant_id=variant.pk, warehouse=wh, quantity_delta=100)
    wh.is_active = False  # how sales are paused
    wh.save()
    assert get_available_to_sell(variant.pk) == 0
    with pytest.raises(ValidationError):
        reserve_stock(variant_id=variant.pk, owner_key="session:x", quantity=1)

    client.force_login(staff)
    assert URL + "import-csv/" in client.get(URL).content.decode()
    text = f"variant_sku,counted_quantity,warehouse_code,count_ref\n{variant.sku},4,SP-1,r1\n"
    sheet = SimpleUploadedFile("recount.csv", text.encode("utf-8-sig"), content_type="text/csv")
    assert client.post(URL + "import-csv/", {"csv_file": sheet}).status_code == 302
    saved = InventoryAdjustment.objects.get(variant_id=variant.pk)
    assert (saved.quantity, saved.status, saved.approved_by) == (-96, "approved", staff)

    wh.is_active = True
    wh.save()
    assert get_available_to_sell(variant.pk) == 4


def test_the_blank_sheet_matches_the_opening_sheet() -> None:
    data = Path(__file__).resolve().parents[3] / "data"
    sheets = []
    for name in ("avn_nexora_stock_recount.csv", "avn_nexora_stock_count.csv"):
        with (data / name).open(encoding="utf-8-sig", newline="") as handle:
            sheets.append([row["variant_sku"] for row in csv.DictReader(handle)])
    assert sheets[0] == sheets[1] and len(set(sheets[0])) == 93
