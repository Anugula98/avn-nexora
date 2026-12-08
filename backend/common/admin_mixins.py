from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import openpyxl
from django.conf import settings
from django.contrib import admin, messages
from django.db import models
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.dateparse import parse_date, parse_datetime
from unfold.decorators import action

_SKIP_FIELD_NAMES = {"password", "search_vector"}


def _is_exportable_field(field: models.Field[Any, Any]) -> bool:
    if field.name in _SKIP_FIELD_NAMES:
        return False
    if getattr(field, "auto_now", False) or getattr(field, "auto_now_add", False):
        return False
    if field.get_internal_type() == "SearchVectorField":
        return False
    return True


def _sample_value_for_field(field: models.Field[Any, Any]) -> str:
    if field.primary_key:
        return ""
    if isinstance(field, models.BooleanField):
        return "true" if field.default is not False else "false"
    if isinstance(field, models.IntegerField | models.AutoField):
        return "1"
    if isinstance(field, models.DecimalField | models.FloatField):
        return "0.00"
    if isinstance(field, models.DateTimeField):
        return "2026-01-01T00:00:00Z"
    if isinstance(field, models.DateField):
        return "2026-01-01"
    if isinstance(field, models.JSONField):
        return "[]" if field.default is list else "{}"
    if isinstance(field, models.EmailField):
        return "user@example.com"
    if isinstance(field, models.URLField):
        return "https://res.cloudinary.com/example/image/upload/sample.jpg"
    if isinstance(field, models.SlugField):
        return "example-slug"
    choices = getattr(field, "choices", None)
    if choices:
        return str(choices[0][0])
    return ""


def _coerce_field_value(field: models.Field[Any, Any], raw: str) -> Any:
    val = raw.strip()
    if val == "":
        if field.null:
            return None
        if field.has_default():
            return field.get_default()
        return ""
    if isinstance(field, models.BooleanField):
        return val.lower() in {"1", "true", "yes", "y"}
    if isinstance(field, models.IntegerField | models.AutoField):
        return int(val)
    if isinstance(field, models.DecimalField):
        cleaned = re.sub(r"[\s,\xa0₹$%]+|^(?:rs\.?|inr)\s*", "", val, flags=re.IGNORECASE)
        try:
            return Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid decimal for {field.name}: {val}") from exc
    if isinstance(field, models.FloatField):
        return float(val)
    if isinstance(field, models.DateTimeField):
        dt = parse_datetime(val)
        if dt is None:
            raise ValueError(f"Invalid ISO datetime for {field.name}: {val}")
        return dt
    if isinstance(field, models.DateField):
        d = parse_date(val)
        if d is None:
            raise ValueError(f"Invalid ISO date for {field.name}: {val}")
        return d
    if isinstance(field, models.JSONField):
        return json.loads(val)
    return val


def _xlsx_bytes_to_csv_text(data: bytes) -> str:
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb.active
    buf = io.StringIO()
    writer = csv.writer(buf)
    if ws is not None:
        for row in ws.iter_rows(values_only=True):
            if any(cell is not None and str(cell).strip() != "" for cell in row):
                writer.writerow(["" if cell is None else str(cell) for cell in row])
    wb.close()
    return buf.getvalue()


class CSVAdminMixin:
    """Reusable CSV & Excel (.xlsx) export, import, and template download for Unfold ModelAdmins."""

    csv_columns: list[str] = []
    csv_sample_row: list[str] = []
    csv_filename_prefix: str = ""
    actions = ["export_selected_csv", "export_selected_xlsx"]
    actions_list = [
        "import_csv_action",
        "download_template_action",
        "download_xlsx_template_action",
        "export_all_csv_action",
        "export_all_xlsx_action",
    ]

    def get_csv_filename_prefix(self) -> str:
        if self.csv_filename_prefix:
            return self.csv_filename_prefix
        opts = self.model._meta  # type: ignore[attr-defined]
        return f"{opts.app_label}_{opts.model_name}"

    def get_csv_columns(self) -> list[str]:
        if self.csv_columns:
            return self.csv_columns
        opts = self.model._meta  # type: ignore[attr-defined]
        return [f.attname for f in opts.fields if _is_exportable_field(f)]

    def get_csv_sample_row(self) -> list[str]:
        if self.csv_sample_row:
            return self.csv_sample_row
        opts = self.model._meta  # type: ignore[attr-defined]
        field_map = {f.attname: f for f in opts.fields}
        return [
            _sample_value_for_field(field_map[col]) if col in field_map else ""
            for col in self.get_csv_columns()
        ]

    def get_csv_row(self, obj: Any) -> list[str]:
        row: list[str] = []
        for col in self.get_csv_columns():
            val = getattr(obj, col, "")
            if val is None:
                row.append("")
            elif isinstance(val, bool):
                row.append("true" if val else "false")
            elif isinstance(val, datetime | date):
                row.append(val.isoformat())
            elif isinstance(val, dict | list):
                row.append(json.dumps(val))
            else:
                row.append(str(val))
        return row

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        opts = self.model._meta  # type: ignore[attr-defined]
        field_map = {f.attname: f for f in opts.fields if _is_exportable_field(f)}
        field_map.update({f.name: f for f in opts.fields if _is_exportable_field(f)})
        reader = csv.DictReader(io.StringIO(csv_text))
        imported = 0
        errors: list[str] = []
        for idx, raw_row in enumerate(reader, start=2):
            try:
                pk_raw = (raw_row.get("id") or "").strip()
                defaults: dict[str, Any] = {}
                for col, raw_val in raw_row.items():
                    if not col or col == "id" or col not in field_map:
                        continue
                    field = field_map[col]
                    defaults[field.attname] = _coerce_field_value(field, raw_val or "")
                if pk_raw:
                    self.model.objects.update_or_create(  # type: ignore[attr-defined]
                        pk=int(pk_raw), defaults=defaults
                    )
                else:
                    self.model.objects.create(**defaults)  # type: ignore[attr-defined]
                imported += 1
            except Exception as exc:
                errors.append(f"Row {idx}: {exc}")
        return imported, errors

    def _csv_response(self, filename: str, rows: list[list[str]]) -> HttpResponse:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(self.get_csv_columns())
        for row in rows:
            writer.writerow(row)
        resp = HttpResponse(buf.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp

    def _xlsx_response(self, filename: str, rows: list[list[str]]) -> HttpResponse:
        wb = openpyxl.Workbook()
        ws = wb.active
        if ws is not None:
            ws.title = self.get_csv_filename_prefix()[:31]
            ws.append(self.get_csv_columns())
            for row in rows:
                ws.append(row)
        out = io.BytesIO()
        wb.save(out)
        resp = HttpResponse(
            out.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp

    @admin.action(description="Export selected rows as CSV")
    def export_selected_csv(self, request: HttpRequest, queryset: QuerySet[Any]) -> HttpResponse:
        rows = [self.get_csv_row(obj) for obj in queryset]
        return self._csv_response(f"{self.get_csv_filename_prefix()}_export.csv", rows)

    @admin.action(description="Export selected rows as Excel (.xlsx)")
    def export_selected_xlsx(self, request: HttpRequest, queryset: QuerySet[Any]) -> HttpResponse:
        rows = [self.get_csv_row(obj) for obj in queryset]
        return self._xlsx_response(f"{self.get_csv_filename_prefix()}_export.xlsx", rows)

    @action(description="Export All CSV", url_path="export-all-csv")
    def export_all_csv_action(self, request: HttpRequest) -> HttpResponse:
        qs = self.get_queryset(request)  # type: ignore[attr-defined]
        rows = [self.get_csv_row(obj) for obj in qs]
        return self._csv_response(f"{self.get_csv_filename_prefix()}_all.csv", rows)

    @action(description="Export All Excel", url_path="export-all-xlsx")
    def export_all_xlsx_action(self, request: HttpRequest) -> HttpResponse:
        qs = self.get_queryset(request)  # type: ignore[attr-defined]
        rows = [self.get_csv_row(obj) for obj in qs]
        return self._xlsx_response(f"{self.get_csv_filename_prefix()}_all.xlsx", rows)

    @action(description="CSV Template", url_path="csv-template")
    def download_template_action(self, request: HttpRequest) -> HttpResponse:
        sample = self.get_csv_sample_row()
        rows = [sample] if sample else []
        return self._csv_response(f"{self.get_csv_filename_prefix()}_template.csv", rows)

    @action(description="Excel Template", url_path="xlsx-template")
    def download_xlsx_template_action(self, request: HttpRequest) -> HttpResponse:
        sample = self.get_csv_sample_row()
        rows = [sample] if sample else []
        return self._xlsx_response(f"{self.get_csv_filename_prefix()}_template.xlsx", rows)

    @action(description="Import CSV / Excel", url_path="import-csv")
    def import_csv_action(self, request: HttpRequest) -> HttpResponse:
        opts = self.model._meta  # type: ignore[attr-defined]
        changelist_url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
        template_url = reverse(
            f"admin:{opts.app_label}_{opts.model_name}_download_template_action"
        )
        xlsx_template_url = reverse(
            f"admin:{opts.app_label}_{opts.model_name}_download_xlsx_template_action"
        )
        state_key = f"csv_import:{opts.app_label}.{opts.model_name}"
        progress: dict[str, Any] | None = None
        if request.method == "POST":
            upload_file = request.FILES.get("csv_file")
            state = request.session.get(state_key)
            try:
                if upload_file:
                    raw_bytes = upload_file.read()
                    if (upload_file.name or "").lower().endswith(".xlsx"):
                        csv_text = _xlsx_bytes_to_csv_text(raw_bytes)
                    else:
                        csv_text = raw_bytes.decode("utf-8-sig")
                    parsed = [r for r in csv.reader(io.StringIO(csv_text)) if any(r)]
                    if not parsed:
                        raise ValueError("The file is empty.")
                    state = {
                        "header": parsed[0],
                        "rows": parsed[1:],
                        "pos": 0,
                        "imported": 0,
                        "errors": [],
                    }
                elif "continue" not in request.POST or not state:
                    state = None
                    messages.error(request, "Please select a .csv or .xlsx file to upload.")
                if state:
                    batch_size = int(getattr(settings, "CSV_IMPORT_BATCH_SIZE", 20))
                    total = len(state["rows"])
                    start = state["pos"]
                    end = total if batch_size <= 0 else min(start + batch_size, total)
                    buf = io.StringIO()
                    writer = csv.writer(buf)
                    writer.writerow(state["header"])
                    writer.writerows(state["rows"][start:end])
                    imported, errors = self.import_csv_text(buf.getvalue(), request)
                    state["imported"] += imported
                    def _offset_row(match: re.Match[str], offset: int = start) -> str:
                        return f"Row {int(match.group(1)) + offset}"

                    state["errors"] += [
                        re.sub(r"^Row (\d+)", _offset_row, err) for err in errors
                    ]
                    state["pos"] = end
                    if end < total:
                        request.session[state_key] = state
                        progress = {"done": end, "total": total, "imported": state["imported"]}
                    else:
                        request.session.pop(state_key, None)
                        if state["imported"]:
                            messages.success(
                                request, f"Imported {state['imported']} row(s) successfully."
                            )
                        for err in state["errors"][:10]:
                            messages.error(request, err)
                        if not state["errors"]:
                            return HttpResponseRedirect(changelist_url)
            except UnicodeDecodeError:
                messages.error(request, "CSV file must be UTF-8 encoded.")
            except Exception as exc:
                request.session.pop(state_key, None)
                messages.error(request, f"Import failed: {exc}")
        context = {
            **self.admin_site.each_context(request),  # type: ignore[attr-defined]
            "progress": progress,
            "opts": opts,
            "model_verbose_name_plural": opts.verbose_name_plural,
            "columns_csv": ", ".join(self.get_csv_columns()),
            "template_url": template_url,
            "xlsx_template_url": xlsx_template_url,
            "changelist_url": changelist_url,
            "title": f"Import {opts.verbose_name_plural}",
        }
        return TemplateResponse(request, "admin/catalog/csv_import.html", context)

    def get_urls(self) -> list[Any]:
        urls = super().get_urls()  # type: ignore[misc]
        opts = self.model._meta  # type: ignore[attr-defined]
        custom = [
            path(
                "import-csv/",
                self.admin_site.admin_view(self.import_csv_action),  # type: ignore[attr-defined]
                name=f"{opts.app_label}_{opts.model_name}_import_csv_action",
            ),
            path(
                "csv-template/",
                self.admin_site.admin_view(self.download_template_action),  # type: ignore[attr-defined]
                name=f"{opts.app_label}_{opts.model_name}_download_template_action",
            ),
            path(
                "xlsx-template/",
                self.admin_site.admin_view(self.download_xlsx_template_action),  # type: ignore[attr-defined]
                name=f"{opts.app_label}_{opts.model_name}_download_xlsx_template_action",
            ),
            path(
                "export-all-csv/",
                self.admin_site.admin_view(self.export_all_csv_action),  # type: ignore[attr-defined]
                name=f"{opts.app_label}_{opts.model_name}_export_all_csv_action",
            ),
            path(
                "export-all-xlsx/",
                self.admin_site.admin_view(self.export_all_xlsx_action),  # type: ignore[attr-defined]
                name=f"{opts.app_label}_{opts.model_name}_export_all_xlsx_action",
            ),
        ]
        return custom + urls
