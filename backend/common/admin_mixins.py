from __future__ import annotations

import csv
import io
from typing import Any

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from unfold.decorators import action


class CSVAdminMixin:
    """Reusable CSV export, import view, and blank template download for Unfold ModelAdmins."""

    csv_columns: list[str] = []
    csv_sample_row: list[str] = []
    csv_filename_prefix: str = "export"

    def get_csv_row(self, obj: Any) -> list[str]:
        raise NotImplementedError

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        raise NotImplementedError

    def _csv_response(self, filename: str, rows: list[list[str]]) -> HttpResponse:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(self.csv_columns)
        for row in rows:
            writer.writerow(row)
        resp = HttpResponse(buf.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp

    @admin.action(description="Export selected rows as CSV")
    def export_selected_csv(self, request: HttpRequest, queryset: QuerySet[Any]) -> HttpResponse:
        rows = [self.get_csv_row(obj) for obj in queryset]
        return self._csv_response(f"{self.csv_filename_prefix}_export.csv", rows)

    @action(description="Export All CSV", url_path="export-all-csv")
    def export_all_csv_action(self, request: HttpRequest) -> HttpResponse:
        qs = self.get_queryset(request)  # type: ignore[attr-defined]
        rows = [self.get_csv_row(obj) for obj in qs]
        return self._csv_response(f"{self.csv_filename_prefix}_all.csv", rows)

    @action(description="Download CSV Template", url_path="csv-template")
    def download_template_action(self, request: HttpRequest) -> HttpResponse:
        rows = [self.csv_sample_row] if self.csv_sample_row else []
        return self._csv_response(f"{self.csv_filename_prefix}_template.csv", rows)

    @action(description="Import CSV", url_path="import-csv")
    def import_csv_action(self, request: HttpRequest) -> HttpResponse:
        opts = self.model._meta  # type: ignore[attr-defined]
        changelist_url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
        template_url = reverse(
            f"admin:{opts.app_label}_{opts.model_name}_download_template_action"
        )
        if request.method == "POST":
            csv_file = request.FILES.get("csv_file")
            if not csv_file:
                messages.error(request, "Please select a CSV file to upload.")
            else:
                try:
                    csv_text = csv_file.read().decode("utf-8-sig")
                    imported, errors = self.import_csv_text(csv_text, request)
                    if imported:
                        messages.success(request, f"Imported {imported} row(s) successfully.")
                    for err in errors[:10]:
                        messages.error(request, err)
                    if not errors:
                        return HttpResponseRedirect(changelist_url)
                except UnicodeDecodeError:
                    messages.error(request, "CSV file must be UTF-8 encoded.")
        context = {
            **self.admin_site.each_context(request),  # type: ignore[attr-defined]
            "opts": opts,
            "model_verbose_name_plural": opts.verbose_name_plural,
            "columns_csv": ", ".join(self.csv_columns),
            "template_url": template_url,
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
                "export-all-csv/",
                self.admin_site.admin_view(self.export_all_csv_action),  # type: ignore[attr-defined]
                name=f"{opts.app_label}_{opts.model_name}_export_all_csv_action",
            ),
        ]
        return custom + urls
