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
from django.contrib.admin.views.main import ChangeList
from django.db import models, transaction
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.dateparse import parse_date, parse_datetime
from django.utils.html import format_html
from unfold.decorators import action

from audit.services import record_audit_event
from common.admin_links import SoftLinkMixin

_SKIP_FIELD_NAMES = {"password", "mfa_secret", "mfa_last_used_step", "search_vector"}

#: Fields that name a record for people, in order of preference (only unique ones count).
NATURAL_KEYS = ("code", "sku", "slug", "email", "name", "label", "title")
#: Of those, the ones that may find a row to update without the screen asking for it.
MATCH_KEYS = ("code", "sku", "slug")
MANY_SEPARATOR = "|"


def natural_key(model: type[models.Model], keys: tuple[str, ...] = NATURAL_KEYS) -> str:
    """The first unique field of ``model`` among ``keys``, or ``""``."""
    unique = {f.name for f in model._meta.fields if f.unique and not f.primary_key}
    return next((key for key in keys if key in unique), "")


def resolve_link(field: models.Field[Any, Any], raw: str) -> Any:
    """The primary key of the record a CSV cell names: by its code, SKU, slug or name.

    A plain number is taken as the record number when the linked table has no such field.
    """
    related = field.related_model
    key = natural_key(related)  # type: ignore[arg-type]
    if not key:
        if raw.isdigit():
            return int(raw)
        raise ValueError(f"{field.name}: give the record number")
    found = related._default_manager.filter(**{key: raw}).values_list("pk", flat=True).first()  # type: ignore[union-attr]
    if found is None and raw.isdigit():  # files written before codes were allowed
        return int(raw)
    if found is None:
        name = related._meta.verbose_name  # type: ignore[union-attr]
        raise ValueError(f"{field.name}: no {name} with {key} '{raw}'")
    return found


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


def _resolve_per_page(request: HttpRequest, default: int, max_show_all: int) -> int:
    raw = (
        getattr(request, "_avn_per_page", None)
        or request.GET.get("per_page")
        or request.COOKIES.get("avn_admin_per_page")
        or ""
    ).strip().lower()
    if raw == "all":
        return max_show_all
    if raw in {"10", "20", "40", "100"}:
        return int(raw)
    return default


class CSVAdminMixin(SoftLinkMixin):
    """Reusable CSV & Excel (.xlsx) export, import, and template download for Unfold ModelAdmins."""

    list_per_page = 10
    list_max_show_all = 10000
    csv_columns: list[str] = []
    csv_sample_row: list[str] = []
    #: For an import whose columns differ from the export: what the template holds instead.
    template_columns: list[str] = []
    template_sample_row: list[str] = []
    csv_filename_prefix: str = ""
    # A unique field that finds the record to update when a row has no id. Empty: always add one.
    csv_match_field: str = ""

    class Media:
        css = {"all": ("catalog/admin_ui.css",)}
        js = ("catalog/admin_ui.js",)
    actions = ["export_selected_csv", "export_selected_xlsx"]
    actions_list = [
        "import_csv_action",
        "download_template_action",
        "download_xlsx_template_action",
        "export_all_csv_action",
        "export_all_xlsx_action",
    ]

    def has_import_csv_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """An import both adds and overwrites records, so it needs both permissions.

        `@action(permissions=...)` hides the button and also refuses the URL itself.
        """
        return bool(
            self.has_add_permission(request)  # type: ignore[attr-defined]
            and self.has_change_permission(request)  # type: ignore[attr-defined]
        )

    def get_list_display(self, request: HttpRequest) -> list[str]:
        cols = list(super().get_list_display(request))  # type: ignore[misc]
        show_pk = getattr(self, "show_record_pk", True)
        if show_pk and not any(col in cols for col in ("id", "pk", "record_pk")):
            cols.insert(0, "record_pk")
        field_names = {f.name for f in self.model._meta.fields}  # type: ignore[attr-defined]
        for ts_field in ("created_at", "updated_at"):
            if ts_field in field_names and ts_field not in cols:
                cols.append(ts_field)
        if "history_link" not in cols:
            cols.append("history_link")
        return cols

    def get_readonly_fields(
        self, request: HttpRequest, obj: Any = None
    ) -> list[str]:
        ro = list(super().get_readonly_fields(request, obj))  # type: ignore[misc]
        field_names = {f.name for f in self.model._meta.fields}  # type: ignore[attr-defined]
        for meta_field in ("created_at", "updated_at", "date_joined", "last_login"):
            if meta_field in field_names and meta_field not in ro:
                ro.append(meta_field)
        return ro

    @admin.display(description="PK", ordering="pk")
    def record_pk(self, obj: Any) -> str:
        return str(obj.pk)

    @admin.display(description="History")
    def history_link(self, obj: Any) -> str:
        opts = self.model._meta  # type: ignore[attr-defined]
        url = reverse(f"admin:{opts.app_label}_{opts.model_name}_history", args=[obj.pk])
        return format_html(
            '<a href="{}" style="color:#0891b2;font-weight:600;white-space:nowrap;">History</a>',
            url,
        )

    def save_model(
        self, request: HttpRequest, obj: Any, form: Any, change: bool
    ) -> None:
        opts = self.model._meta  # type: ignore[attr-defined]
        changed_fields = [
            f
            for f in getattr(form, "changed_data", [])
            if any(mf.name == f for mf in opts.concrete_fields) and f != "password"
        ]
        old_values: dict[str, Any] = {}
        if change and obj.pk and changed_fields:
            db_row = self.model.objects.filter(pk=obj.pk).values(*changed_fields).first()  # type: ignore[attr-defined]
            if db_row:
                old_values = {
                    k: (
                        v.isoformat()
                        if isinstance(v, datetime | date)
                        else (str(v) if isinstance(v, Decimal) else v)
                    )
                    for k, v in db_row.items()
                }
        super().save_model(request, obj, form, change)  # type: ignore[misc]
        if opts.model_name == "auditlog":
            return
        new_values: dict[str, Any] = {
            "changed_fields": changed_fields,
            "repr": str(obj)[:200],
        }
        for k in changed_fields:
            v = getattr(obj, k, None)
            if isinstance(v, datetime | date):
                new_values[k] = v.isoformat()
            elif isinstance(v, Decimal | models.Model):
                new_values[k] = str(v)
            else:
                new_values[k] = v
        record_audit_event(  # transaction-ok: Django admin's own transaction
            action="update" if change else "create",
            model_name=f"{opts.app_label}.{opts.object_name}",
            object_id=str(obj.pk),
            actor=request.user,
            old_values=old_values,
            new_values=new_values,
        )

    def delete_model(self, request: HttpRequest, obj: Any) -> None:
        opts = self.model._meta  # type: ignore[attr-defined]
        obj_id = str(obj.pk)
        obj_repr = str(obj)[:200]
        super().delete_model(request, obj)  # type: ignore[misc]
        if opts.model_name == "auditlog":
            return
        record_audit_event(  # transaction-ok: Django admin's own transaction
            action="delete",
            model_name=f"{opts.app_label}.{opts.object_name}",
            object_id=obj_id,
            actor=request.user,
            old_values={"repr": obj_repr},
        )

    def get_csv_filename_prefix(self) -> str:
        if self.csv_filename_prefix:
            return self.csv_filename_prefix
        opts = self.model._meta  # type: ignore[attr-defined]
        return f"{opts.app_label}_{opts.model_name}"

    def get_csv_columns(self) -> list[str]:
        if self.csv_columns:
            return self.csv_columns
        opts = self.model._meta  # type: ignore[attr-defined]
        columns = [f.attname for f in opts.fields if _is_exportable_field(f)]
        return columns + [f.name for f in opts.many_to_many]

    def get_csv_sample_row(self) -> list[str]:
        if self.csv_sample_row:
            return self.csv_sample_row
        opts = self.model._meta  # type: ignore[attr-defined]
        field_map = {f.attname: f for f in opts.fields}
        return [
            _sample_value_for_field(field_map[col]) if col in field_map else ""
            for col in self.get_csv_columns()
        ]

    def get_template_columns(self) -> list[str]:
        """The columns the import reads. Set ``template_columns`` when the export has others."""
        return self.template_columns or self.get_csv_columns()

    def get_template_sample_row(self) -> list[str]:
        return self.template_sample_row if self.template_columns else self.get_csv_sample_row()

    def _drop_template_example(
        self, header: list[str], rows: list[list[str]]
    ) -> tuple[list[list[str]], list[int], list[int]]:
        """Leave out rows that are exactly the template's example row (PROD-071).

        The downloaded template starts with an example; imported unchanged it would write sample
        data, for example a stock count of 12 for a real SKU. Returns the rows to import, their row
        numbers in the file (the header is row 1) and the numbers of the rows left out.
        """
        example = self.get_template_sample_row()
        sample = dict(zip(self.get_template_columns(), example, strict=False))
        if not any(v.strip() for v in sample.values()):
            return rows, list(range(2, len(rows) + 2)), []
        names = [h.strip() for h in header]
        kept: list[list[str]] = []
        numbers: list[int] = []
        skipped: list[int] = []
        for number, row in enumerate(rows, start=2):
            cells = {name: (row[i] if i < len(row) else "").strip() for i, name in enumerate(names)}
            if (
                set(cells) >= set(sample)
                and all(cells[col] == value.strip() for col, value in sample.items())
                and not any(cells[col] for col in set(cells) - set(sample))
            ):
                skipped.append(number)
                continue
            kept.append(row)
            numbers.append(number)
        return kept, numbers, skipped

    def get_csv_row(self, obj: Any) -> list[str]:
        row: list[str] = []
        many = {f.name: f for f in obj._meta.many_to_many}
        for col in self.get_csv_columns():
            if col in many:
                key = natural_key(many[col].related_model) or "pk"
                values = getattr(obj, col).values_list(key, flat=True)
                row.append(MANY_SEPARATOR.join(str(v) for v in values))
                continue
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
        # A link named without "_id" holds the linked record's code, SKU, slug or name.
        by_code = {
            f.name: f
            for f in opts.fields
            if _is_exportable_field(f) and f.is_relation and f.name != f.attname
        }
        field_map.update({f.name: f for f in opts.fields if _is_exportable_field(f)})
        many = {f.name: f for f in opts.many_to_many}
        match = self.csv_match_field or natural_key(self.model, MATCH_KEYS)  # type: ignore[attr-defined]
        reader = csv.DictReader(io.StringIO(csv_text))
        imported = 0
        errors: list[str] = []
        for idx, raw_row in enumerate(reader, start=2):
            try:
                pk_raw = (raw_row.get("id") or "").strip()
                defaults: dict[str, Any] = {}
                links: dict[str, list[Any]] = {}
                for col, raw_val in raw_row.items():
                    if not col or col == "id":
                        continue
                    value = (raw_val or "").strip()
                    if col in many:
                        parts = [p.strip() for p in value.split(MANY_SEPARATOR) if p.strip()]
                        links[col] = [resolve_link(many[col], p) for p in parts]
                        continue
                    if col not in field_map:
                        continue
                    field = field_map[col]
                    if col in by_code and value:
                        defaults[field.attname] = resolve_link(field, value)
                    else:
                        defaults[field.attname] = _coerce_field_value(field, value)
                with transaction.atomic():  # a bad row must not break the ones after it
                    if pk_raw:
                        obj, _ = self.model.objects.update_or_create(  # type: ignore[attr-defined]
                            pk=opts.pk.to_python(pk_raw), defaults=defaults
                        )
                    elif match and defaults.get(match):
                        obj, _ = self.model.objects.update_or_create(  # type: ignore[attr-defined]
                            **{match: defaults[match]}, defaults=defaults
                        )
                    else:
                        obj = self.model.objects.create(**defaults)  # type: ignore[attr-defined]
                    for name, pks in links.items():
                        getattr(obj, name).set(pks)
                imported += 1
            except Exception as exc:
                errors.append(f"Row {idx}: {exc}")
        return imported, errors

    def _csv_response(
        self, filename: str, rows: list[list[str]], columns: list[str] | None = None
    ) -> HttpResponse:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(columns or self.get_csv_columns())
        for row in rows:
            writer.writerow(row)
        resp = HttpResponse(buf.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp

    def _xlsx_response(
        self, filename: str, rows: list[list[str]], columns: list[str] | None = None
    ) -> HttpResponse:
        wb = openpyxl.Workbook()
        ws = wb.active
        if ws is not None:
            ws.title = self.get_csv_filename_prefix()[:31]
            ws.append(columns or self.get_csv_columns())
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

    @action(description="Export All CSV", url_path="export-all-csv", permissions=["view"])
    def export_all_csv_action(self, request: HttpRequest) -> HttpResponse:
        qs = self.get_queryset(request)  # type: ignore[attr-defined]
        rows = [self.get_csv_row(obj) for obj in qs]
        return self._csv_response(f"{self.get_csv_filename_prefix()}_all.csv", rows)

    @action(description="Export All Excel", url_path="export-all-xlsx", permissions=["view"])
    def export_all_xlsx_action(self, request: HttpRequest) -> HttpResponse:
        qs = self.get_queryset(request)  # type: ignore[attr-defined]
        rows = [self.get_csv_row(obj) for obj in qs]
        return self._xlsx_response(f"{self.get_csv_filename_prefix()}_all.xlsx", rows)

    @action(description="CSV Template", url_path="csv-template", permissions=["view"])
    def download_template_action(self, request: HttpRequest) -> HttpResponse:
        sample = self.get_template_sample_row()
        rows = [sample] if sample else []
        columns = self.get_template_columns()
        return self._csv_response(f"{self.get_csv_filename_prefix()}_template.csv", rows, columns)

    @action(description="Excel Template", url_path="xlsx-template", permissions=["view"])
    def download_xlsx_template_action(self, request: HttpRequest) -> HttpResponse:
        sample = self.get_template_sample_row()
        rows = [sample] if sample else []
        columns = self.get_template_columns()
        return self._xlsx_response(f"{self.get_csv_filename_prefix()}_template.xlsx", rows, columns)

    @action(
        description="Import CSV / Excel", url_path="import-csv", permissions=["import_csv"]
    )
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
                    rows, numbers, skipped = self._drop_template_example(parsed[0], parsed[1:])
                    for number in skipped:
                        messages.warning(
                            request,
                            f"Row {number} is the template's example row; it was not imported.",
                        )
                    state = {
                        "header": parsed[0],
                        "rows": rows,
                        "numbers": numbers,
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
                    numbers = state.get("numbers") or []

                    def _offset_row(match: re.Match[str], offset: int = start) -> str:
                        # Row 2 of the batch is row numbers[offset] of the uploaded file.
                        at = int(match.group(1)) - 2 + offset
                        if 0 <= at < len(numbers):
                            return f"Row {numbers[at]}"
                        return f"Row {int(match.group(1)) + offset}"

                    found = [re.sub(r"^Row (\d+)", _offset_row, err) for err in errors]
                    # A fault of the whole file comes back with every batch: say it once.
                    state["errors"] += [err for err in found if err not in state["errors"]]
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
            "columns_csv": ", ".join(self.get_template_columns()),
            "template_url": template_url,
            "xlsx_template_url": xlsx_template_url,
            "changelist_url": changelist_url,
            "title": f"Import {opts.verbose_name_plural}",
        }
        return TemplateResponse(request, "admin/catalog/csv_import.html", context)

    def get_changelist(self, request: HttpRequest, **kwargs: Any) -> type[ChangeList]:
        base_cl: type[ChangeList] = super().get_changelist(request, **kwargs)  # type: ignore[misc]
        per_page = _resolve_per_page(request, self.list_per_page, self.list_max_show_all)

        class DynamicPerPageChangeList(base_cl):  # type: ignore[valid-type, misc]
            def __init__(self, *args: Any, **cl_kwargs: Any) -> None:
                args_list = list(args)
                if len(args_list) > 8:
                    args_list[8] = per_page
                else:
                    cl_kwargs["list_per_page"] = per_page
                super().__init__(*args_list, **cl_kwargs)

        return DynamicPerPageChangeList

    def changelist_view(
        self, request: HttpRequest, extra_context: dict[str, Any] | None = None
    ) -> HttpResponse:
        raw_per_page = request.GET.get("per_page")
        if raw_per_page is not None:
            request._avn_per_page = raw_per_page  # type: ignore[attr-defined]
            mutable_get = request.GET.copy()
            mutable_get.pop("per_page", None)
            request.GET = mutable_get  # type: ignore[assignment]
        response = super().changelist_view(request, extra_context=extra_context)  # type: ignore[misc]
        if raw_per_page is not None and raw_per_page.strip().lower() in {
            "10",
            "20",
            "40",
            "100",
            "all",
        }:
            response.set_cookie(
                "avn_admin_per_page", raw_per_page.strip().lower(), max_age=86400 * 30
            )
        return response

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


class ActiveToggleMixin:
    """Reusable bulk activate / deactivate (soft-archive) actions for models with is_active."""

    def set_active(self, queryset: QuerySet[Any], active: bool) -> int:
        return queryset.update(is_active=active)

    def _switch(self, request: HttpRequest, queryset: QuerySet[Any], active: bool) -> int:
        """Switch the rows and write one audit line that names them, as a single edit does."""
        opts = queryset.model._meta
        pks = [str(pk) for pk in queryset.values_list("pk", flat=True)]
        with transaction.atomic():
            updated = self.set_active(queryset, active)
            if pks:
                record_audit_event(
                    action="activate" if active else "deactivate",
                    model_name=f"{opts.app_label}.{opts.object_name}",
                    object_id=pks[0] if len(pks) == 1 else "bulk",
                    actor=request.user,
                    new_values={"is_active": active, "ids": pks},
                )
        return updated

    @admin.action(description="Activate selected", permissions=["change"])
    def activate_selected(self, request: HttpRequest, queryset: QuerySet[Any]) -> None:
        updated = self._switch(request, queryset, True)
        messages.success(request, f"Activated {updated} item(s).")

    @admin.action(description="Deactivate / Archive selected", permissions=["change"])
    def deactivate_selected(self, request: HttpRequest, queryset: QuerySet[Any]) -> None:
        updated = self._switch(request, queryset, False)
        messages.success(request, f"Deactivated {updated} item(s).")
