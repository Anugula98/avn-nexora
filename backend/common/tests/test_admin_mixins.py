from __future__ import annotations

import io
from datetime import UTC, date, datetime
from decimal import Decimal

import openpyxl
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import models

from accounts.models import User
from common.admin_mixins import (
    _coerce_field_value,
    _sample_value_for_field,
    _xlsx_bytes_to_csv_text,
)
from common.models import FeatureFlag


@pytest.mark.django_db
def test_csv_and_xlsx_admin_endpoints(client, settings) -> None:
    settings.ALLOWED_HOSTS = ["*", "testserver", "localhost"]
    admin_user = User.objects.create_superuser(
        email="admin-csv@nexora.test",
        password="StrongPassword123!",
        full_name="Admin CSV",
    )
    client.force_login(admin_user)

    base = "/admin/common/featureflag/"
    assert client.get(base + "csv-template/").status_code == 200
    xlsx_tpl = client.get(base + "xlsx-template/")
    assert xlsx_tpl.status_code == 200
    assert "spreadsheetml" in xlsx_tpl["Content-Type"]

    # Import CSV into generic FeatureFlagAdmin
    csv_bytes = b"id,name,enabled,description\n,flag_one,true,First flag\n,flag_two,false,Second\n"
    resp = client.post(
        base + "import-csv/",
        {"csv_file": SimpleUploadedFile("flags.csv", csv_bytes, content_type="text/csv")},
    )
    assert resp.status_code == 302
    assert FeatureFlag.objects.filter(name="flag_one", enabled=True).exists()

    # Import .xlsx into generic FeatureFlagAdmin (including update by id)
    flag_one = FeatureFlag.objects.get(name="flag_one")
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["id", "name", "enabled", "description"])
    ws.append([flag_one.pk, "flag_one", "false", "Updated via xlsx"])
    buf = io.BytesIO()
    wb.save(buf)
    xlsx_resp = client.post(
        base + "import-csv/",
        {
            "csv_file": SimpleUploadedFile(
                "flags.xlsx",
                buf.getvalue(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert xlsx_resp.status_code == 302
    flag_one.refresh_from_db()
    assert flag_one.enabled is False

    # Export all CSV and Excel
    all_csv = client.get(base + "export-all-csv/")
    assert all_csv.status_code == 200
    assert b"flag_one" in all_csv.content

    all_xlsx = client.get(base + "export-all-xlsx/")
    assert all_xlsx.status_code == 200
    assert "flag_one" in _xlsx_bytes_to_csv_text(all_xlsx.content)

    # Bulk actions (export_selected_csv & export_selected_xlsx)
    sel_csv = client.post(
        base,
        {"action": "export_selected_csv", "_selected_action": [str(flag_one.pk)]},
    )
    assert sel_csv.status_code == 200
    assert b"flag_one" in sel_csv.content

    sel_xlsx = client.post(
        base,
        {"action": "export_selected_xlsx", "_selected_action": [str(flag_one.pk)]},
    )
    assert sel_xlsx.status_code == 200

    # Pagination per_page (default 10, 20, 40, 100, all)
    assert client.get(base).status_code == 200
    r20 = client.get(base + "?per_page=20")
    assert r20.status_code == 200
    assert r20.cookies["avn_admin_per_page"].value == "20"
    rall = client.get(base + "?per_page=all")
    assert rall.status_code == 200
    assert rall.cookies["avn_admin_per_page"].value == "all"

    # Import GET + missing file + invalid UTF-8
    assert client.get(base + "import-csv/").status_code == 200
    assert client.post(base + "import-csv/", {}).status_code == 200
    bad_utf8 = client.post(
        base + "import-csv/",
        {"csv_file": SimpleUploadedFile("bad.csv", b"\xff\xfe", content_type="text/csv")},
    )
    assert bad_utf8.status_code == 200


def test_admin_mixin_field_helpers() -> None:
    assert _sample_value_for_field(models.BooleanField(default=True)) == "true"
    assert _sample_value_for_field(models.IntegerField()) == "1"
    assert _sample_value_for_field(models.DecimalField(max_digits=5, decimal_places=2)) == "0.00"
    assert _sample_value_for_field(models.DateTimeField()) == "2026-01-01T00:00:00Z"
    assert _sample_value_for_field(models.DateField()) == "2026-01-01"
    assert _sample_value_for_field(models.JSONField(default=list)) == "[]"
    assert _sample_value_for_field(models.EmailField()) == "user@example.com"
    assert _sample_value_for_field(models.URLField()).startswith("https://")
    assert _sample_value_for_field(models.SlugField()) == "example-slug"

    assert _coerce_field_value(models.BooleanField(), "yes") is True
    assert _coerce_field_value(models.IntegerField(), "42") == 42
    assert _coerce_field_value(
        models.DecimalField(max_digits=5, decimal_places=2), "12.50"
    ) == Decimal("12.50")
    assert _coerce_field_value(models.FloatField(), "3.5") == 3.5
    assert _coerce_field_value(models.JSONField(), '{"a": 1}') == {"a": 1}
    assert _coerce_field_value(models.DateField(), "2026-01-02") == date(2026, 1, 2)
    assert _coerce_field_value(models.DateTimeField(), "2026-01-02T03:04:05Z") == datetime(
        2026, 1, 2, 3, 4, 5, tzinfo=UTC
    )
    assert _coerce_field_value(models.CharField(null=True), "") is None
    with pytest.raises(ValueError):
        _coerce_field_value(models.DecimalField(max_digits=5, decimal_places=2), "abc")
    with pytest.raises(ValueError):
        _coerce_field_value(models.DateTimeField(), "not-a-date")
    with pytest.raises(ValueError):
        _coerce_field_value(models.DateField(), "not-a-date")
