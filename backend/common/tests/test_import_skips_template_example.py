"""An import never writes the template's example row (PROD-071).

Every CSV and Excel template in Django admin starts with an example. Left in the file, it used to be
imported as data: a stock recount of 12 for a real SKU, the sample finish "Matte", sample tax rows.
"""

from __future__ import annotations

import csv
import io

import pytest
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.models import User
from common.models import FeatureFlag
from inventory.models import InventoryAdjustment

pytestmark = pytest.mark.django_db

FLAGS = "/admin/common/featureflag/"
RECOUNT = "/admin/inventory/inventoryadjustment/"


@pytest.fixture
def staff(client, settings):
    settings.ALLOWED_HOSTS = ["*", "testserver", "localhost"]
    user = User.objects.create_superuser(
        email="importer@nexora.test", password="StrongPassword123!", full_name="Importer"
    )
    client.force_login(user)
    return client


def _template_rows(client, base: str) -> list[list[str]]:
    resp = client.get(base + "csv-template/")
    assert resp.status_code == 200
    return list(csv.reader(io.StringIO(resp.content.decode("utf-8"))))


def _post_csv(client, base: str, rows: list[list[str]]):
    buf = io.StringIO()
    csv.writer(buf).writerows(rows)
    upload = SimpleUploadedFile("data.csv", buf.getvalue().encode(), content_type="text/csv")
    return client.post(base + "import-csv/", {"csv_file": upload})


def _messages(resp) -> list[str]:
    return [str(m) for m in get_messages(resp.wsgi_request)]


def test_unchanged_example_row_is_left_out_and_the_rest_imports(staff) -> None:
    header, example = _template_rows(staff, FLAGS)
    real = dict(zip(header, example, strict=True)) | {"name": "real_flag"}
    before = FeatureFlag.objects.count()

    resp = _post_csv(staff, FLAGS, [header, example, [real[c] for c in header]])

    assert resp.status_code == 302
    assert FeatureFlag.objects.count() == before + 1
    assert FeatureFlag.objects.filter(name="real_flag").exists()
    assert "Row 2 is the template's example row; it was not imported." in _messages(resp)


def test_a_changed_example_row_is_imported(staff) -> None:
    header, example = _template_rows(staff, FLAGS)
    changed = dict(zip(header, example, strict=True)) | {"name": "edited_example"}

    resp = _post_csv(staff, FLAGS, [header, [changed[c] for c in header]])

    assert resp.status_code == 302
    assert FeatureFlag.objects.filter(name="edited_example").exists()
    assert not any("example row" in m for m in _messages(resp))


def test_unchanged_stock_recount_template_changes_no_stock(staff) -> None:
    rows = _template_rows(staff, RECOUNT)
    assert rows[1][:2] == ["AVN-PLAP-001", "12"]  # the example this guards against

    resp = _post_csv(staff, RECOUNT, rows)

    assert InventoryAdjustment.objects.count() == 0
    assert "Row 2 is the template's example row; it was not imported." in _messages(resp)


def test_unchanged_excel_template_is_left_out_too(staff) -> None:
    before = FeatureFlag.objects.count()
    xlsx = staff.get(FLAGS + "xlsx-template/").content
    upload = SimpleUploadedFile(
        "data.xlsx",
        xlsx,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    resp = staff.post(FLAGS + "import-csv/", {"csv_file": upload})

    assert FeatureFlag.objects.count() == before
    assert "Row 2 is the template's example row; it was not imported." in _messages(resp)


def test_error_rows_keep_their_file_numbers_after_a_skip(staff) -> None:
    rows = _template_rows(staff, RECOUNT)
    rows.append(["NO-SUCH-SKU", "5", "AVN-WH-001", "recount-2"])

    resp = _post_csv(staff, RECOUNT, rows)

    errors = [m for m in _messages(resp) if m.startswith("Row ") and "example" not in m]
    assert errors and all(m.startswith("Row 3") for m in errors), _messages(resp)
