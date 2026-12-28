"""Country of origin, manufacturer and packer of a product."""

from __future__ import annotations

import csv
import io

import pytest
from rest_framework.test import APIClient

from catalog.models import Product
from catalog.services import export_products_csv, import_products_csv

pytestmark = pytest.mark.django_db

HEADER = "product_name,product_type,brand,category,sku,price_inr,gst_rate,hsn_code,is_active,"
ROW = "Vase,printed_product,AVN Nexora,Decor,V-1,449,0,3926,true,"
MAKER = "AVN Nexora, Electronic City, Bengaluru 560100"


def _import(columns: str, cells: str) -> dict[str, object]:
    return import_products_csv(csv_text=f"{HEADER}{columns}\n{ROW}{cells}\n", actor=None)


def test_import_page_and_export_have_the_origin() -> None:
    result = _import("country_of_origin,manufacturer,packer_importer", f'India,"{MAKER}",')
    assert result == {"imported": 1, "errors": []}
    page = APIClient().get("/api/v1/catalog/products/vase/").json()
    assert page["country_of_origin"] == "India"
    assert page["manufacturer"] == MAKER
    assert page["packer_importer"] == ""
    row = next(csv.DictReader(io.StringIO(export_products_csv())))
    assert (row["country_of_origin"], row["manufacturer"]) == ("India", MAKER)


def test_a_file_without_the_origin_keeps_it_and_a_long_one_is_refused() -> None:
    _import("country_of_origin,manufacturer", f'India,"{MAKER}"')
    assert _import("country_of_origin", "")["errors"] == []
    assert Product.objects.get().manufacturer == MAKER
    assert _import("country_of_origin", "x" * 61)["imported"] == 0
    assert Product.objects.get().country_of_origin == "India"
