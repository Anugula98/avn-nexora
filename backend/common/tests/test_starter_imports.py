"""The starter files in ``backend/data/import`` import cleanly, and again without copies."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

import pytest
from django.contrib import admin
from django.test import RequestFactory

from accounts.models import User
from labels.models import LabelTemplate, LabelTemplateVersion
from printing.models import PrintColor, PrintMaterial

pytestmark = pytest.mark.django_db
def _screen(model: Any) -> Any:
    """The admin of ``model``: a CSVAdminMixin screen, with ``import_csv_text``."""
    return admin.site._registry[model]


FILES = Path(__file__).resolve().parents[2] / "data" / "import"
SCREENS = {
    "printing_01_materials.csv": "printing.PrintMaterial",
    "printing_02_colours.csv": "printing.PrintColor",
    "printing_03_layer_heights.csv": "printing.PrintLayerHeight",
    "printing_04_infill.csv": "printing.PrintInfillOption",
    "printing_05_finishes.csv": "printing.PrintFinishOption",
    "printing_06_delivery_options.csv": "printing.PrintDeliveryOption",
    "printing_07_printers.csv": "printing.PrinterProfile",
    "printing_08_personalised_types.csv": "printing.PersonalisedProductType",
    "label_templates.csv": "labels.LabelTemplate",
    "godowns.csv": "inventory.Warehouse",
}


def _import(name: str) -> tuple[int, list[str], int]:
    from django.apps import apps

    model = apps.get_model(SCREENS[name])
    request = RequestFactory().post("/admin/")
    request.user = User.objects.filter(email="importer@avnnexora.in").first() or (
        User.objects.create_superuser(email="importer@avnnexora.in", password="x")
    )
    text = (FILES / name).read_text(encoding="utf-8")
    done, errors = _screen(model).import_csv_text(text, request)
    return done, errors, model.objects.count()


def test_every_file_has_a_screen() -> None:
    assert sorted(p.name for p in FILES.glob("*.csv")) == sorted(SCREENS)


def test_every_file_imports_and_again_without_copies() -> None:
    for name in sorted(SCREENS):  # numbered files first: materials before what names them
        done, errors, count = _import(name)
        assert errors == [], name
        rows = sum(1 for _ in csv.DictReader(io.StringIO((FILES / name).read_text("utf-8"))))
        assert done == rows, name
        again, errors, count_again = _import(name)
        assert (again, errors, count_again) == (rows, [], count), name


def test_links_and_versions_come_through() -> None:
    for name in sorted(SCREENS):
        _import(name)
    black = PrintColor.objects.get(name="Graphite Black")
    assert set(black.materials.values_list("code", flat=True)) == {"pla", "petg", "standard-resin"}
    assert LabelTemplate.objects.count() == 12
    published = LabelTemplateVersion.objects.filter(status=LabelTemplateVersion.STATUS_PUBLISHED)
    assert published.count() == 12
    assert LabelTemplate.objects.get(code="a4-65-38x21").sheet_config["cols"] == 5


def test_a_changed_layout_becomes_a_new_version() -> None:
    _import("label_templates.csv")
    rows = list(csv.DictReader(io.StringIO((FILES / "label_templates.csv").read_text("utf-8"))))
    row = rows[0]
    row["layout"] = row["layout"].replace('"font_size": 6', '"font_size": 7', 1)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(row))
    writer.writeheader()
    writer.writerow(row)
    request = RequestFactory().post("/admin/")
    request.user = User.objects.create_superuser(email="edit@avnnexora.in", password="x")
    done, errors = _screen(LabelTemplate).import_csv_text(out.getvalue(), request)
    assert (done, errors) == (1, [])
    versions = LabelTemplate.objects.get(code=row["code"]).versions
    assert list(versions.values_list("version", "status")) == [(2, "published"), (1, "archived")]


def test_a_bad_layout_is_refused_with_its_row() -> None:
    text = "code,name,category,width_mm,height_mm,sheet_config,layout,publish\n"
    text += 'bad,Bad,mrp,40,25,,"[{""id"": ""x"", ""type"": ""text"", ""x"": 0, ""y"": 0, '
    text += '""w"": 99, ""h"": 4, ""text"": ""{{nope}}""}]",yes\n'
    request = RequestFactory().post("/admin/")
    request.user = User.objects.create_superuser(email="bad@avnnexora.in", password="x")
    done, errors = _screen(LabelTemplate).import_csv_text(text, request)
    assert done == 0 and len(errors) == 1 and errors[0].startswith("Row 2 (bad)")
    assert not LabelTemplate.objects.filter(code="bad").exists()


def test_a_link_may_name_the_record_by_its_code() -> None:
    model_admin = _screen(PrintMaterial)
    request = RequestFactory().post("/admin/")
    request.user = User.objects.create_superuser(email="link@avnnexora.in", password="x")
    assert model_admin.import_csv_text("code,name\npla,PLA\n", request) == (1, [])
    colour_admin = _screen(PrintColor)
    text = "name,hex_code,materials\nRed,#FF0000,pla|nope\n"
    done, errors = colour_admin.import_csv_text(text, request)
    assert done == 0 and "no print material with code 'nope'" in errors[0]
