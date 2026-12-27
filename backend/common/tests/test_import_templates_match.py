"""A template holds the columns its import reads.

Seven stock screens offered the table's own columns (``variant_id``) while their import read others
(``variant_sku``), so a filled-in template never imported.
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal

import openpyxl
import pytest
from django.contrib import admin
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import Client, RequestFactory

from accounts.models import User
from catalog.models import Brand, Category, Product, ProductVariant
from common.admin_mixins import CSVAdminMixin
from inventory.models import InventoryAdjustment, InventoryLevel, Supplier, Warehouse

pytestmark = pytest.mark.django_db


@pytest.fixture
def boss() -> User:
    return User.objects.create_superuser(email="boss@avnnexora.in", password="x")


@pytest.fixture
def client(boss: User) -> Client:
    client = Client()
    client.force_login(boss)
    return client


@pytest.fixture
def shop() -> None:
    product = Product.objects.create(
        name="PLA",
        slug="pla",
        product_type="filament",
        brand=Brand.objects.create(name="B", slug="b"),
        category=Category.objects.create(name="C", slug="c"),
    )
    ProductVariant.objects.create(
        product=product, sku="000001-01", title="Black", price_inr=Decimal("1.00")
    )
    Warehouse.objects.create(name="Main", code="W-0001", city="B", state="KA", pin_code="1")
    Supplier.objects.create(code="S-1", name="Supplier")


def _template(client: Client, base: str) -> list[list[str]]:
    book = openpyxl.load_workbook(io.BytesIO(client.get(f"{base}xlsx-template/").content))
    return [[str(cell or "") for cell in row] for row in book.active.iter_rows(values_only=True)]


def _send(client: Client, base: str, rows: list[list[str]]) -> list[str]:
    book = openpyxl.Workbook()
    for row in rows:
        book.active.append(row)
    data = io.BytesIO()
    book.save(data)
    upload = SimpleUploadedFile("filled.xlsx", data.getvalue())
    response = client.post(f"{base}import-csv/", {"csv_file": upload})
    return [str(m) for m in get_messages(response.wsgi_request)]


@pytest.mark.parametrize(
    "screen",
    [
        "warehouselocation",
        "stockpolicy",
        "supplierproduct",
        "inventorylevel",
        "inventorybatch",
        "serialnumber",
        "reorderrule",
    ],
)
def test_a_filled_in_excel_template_imports(client: Client, shop: None, screen: str) -> None:
    base = f"/admin/inventory/{screen}/"
    header, example = _template(client, base)
    real = dict(zip(header, example, strict=True))
    ours = {"variant_sku": "000001-01", "warehouse_code": "W-0001", "supplier_code": "S-1"}
    real |= {name: value for name, value in ours.items() if name in real and real[name]}
    if "code" in real:
        real["code"] = "NEW-1"
    rows = admin.site._registry[_model(screen)].model.objects
    before = rows.count()
    said = _send(client, base, [header, example, list(real.values())])
    assert "Imported 1 row(s) successfully." in said
    assert rows.count() == before + 1


def _model(screen: str) -> type:
    return next(m for m in admin.site._registry if m._meta.label_lower == f"inventory.{screen}")


def test_one_person_enters_opening_stock_with_the_template(client: Client, shop: None) -> None:
    base = "/admin/inventory/inventorylevel/"
    header, _ = _template(client, base)
    row = {"variant_sku": "000001-01", "warehouse_code": "W-0001", "quantity_on_hand": "40"}
    _send(client, base, [header, [row.get(name, "") for name in header]])
    assert InventoryLevel.objects.get().quantity_on_hand == 40
    assert not InventoryAdjustment.objects.exists()
    assert "variant_sku" in client.get(f"{base}import-csv/").content.decode()


def test_an_old_template_is_named_once_not_once_per_batch(client: Client, shop: None) -> None:
    rows = [["variant_id", "quantity_on_hand"], *[[str(n), "5"] for n in range(1, 60)]]
    base = "/admin/inventory/inventorylevel/"
    _send(client, base, rows)
    said: list[str] = []
    while not said:  # the import page sends itself on, one batch at a time
        response = client.post(f"{base}import-csv/", {"continue": "1"})
        said = [str(m) for m in get_messages(response.wsgi_request)]
    assert said == ["Missing columns: variant_sku, warehouse_code. Download the template again."]
    assert not InventoryLevel.objects.exists()


def test_no_template_leaves_out_a_column_that_its_import_needs(boss: User) -> None:
    request = RequestFactory().post("/")
    request.user = boss
    faults: list[str] = []
    signs = ("''", "Missing col", "required")
    for model, screen in admin.site._registry.items():
        if not isinstance(screen, CSVAdminMixin) or not screen.has_import_csv_permission(request):
            continue
        text = io.StringIO()
        writer = csv.writer(text)
        writer.writerow(screen.get_template_columns())
        writer.writerow(screen.get_template_sample_row())
        with transaction.atomic():
            _, errors = screen.import_csv_text(text.getvalue(), request)
            transaction.set_rollback(True)
        # "Unknown variant_sku ''": the import looked for a column that the template does not have.
        faults += [f"{model._meta.label}: {e}" for e in errors if any(s in e for s in signs)]
    assert faults == []
