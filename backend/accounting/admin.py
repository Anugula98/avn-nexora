from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from accounting import services
from accounting.files import REVIEW_NOTE
from accounting.models import AccountingExport
from accounts.rbac import has_permission


@admin.register(AccountingExport)
class AccountingExportAdmin(ModelAdmin):
    """Finance asks for an export here and downloads it once it is ready."""

    list_display = ("seller", "date_from", "date_to", "status", "requested_by", "requested_at")
    list_filter = ("status",)

    def get_fieldsets(self, request: HttpRequest, obj: Any = None) -> Any:
        fields = self.get_readonly_fields(request, obj) or ("seller", "date_from", "date_to")
        return ((None, {"fields": fields, "description": REVIEW_NOTE}),)

    def get_readonly_fields(self, request: HttpRequest, obj: Any = None) -> Any:
        if obj is None:
            return ()
        return (*self.list_display, "expires_at", "download")

    def get_queryset(self, request: HttpRequest) -> QuerySet[AccountingExport]:
        return super().get_queryset(request).defer("content")

    # Finance only. Django's own model permissions are not enough for this data.
    def has_view_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return has_permission(request.user, services.PERMISSION)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, services.PERMISSION)

    def has_module_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, services.PERMISSION)

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def save_model(self, request: HttpRequest, obj: Any, form: Any, change: bool) -> None:
        services.request_export(obj, user=request.user)

    @admin.display(description="File")
    def download(self, obj: AccountingExport) -> str:
        if services.is_available(obj):
            url = reverse("admin:accounting_accountingexport_link", args=[obj.pk])
            return format_html('<a href="{}">Download</a>', url)
        if obj.status == AccountingExport.STATUS_WAITING:
            return "Not ready yet. Reload this page in a minute."
        return "Not available. Request a new export."

    def get_urls(self) -> list[Any]:
        link = self.admin_site.admin_view(self.link_view)
        download = self.admin_site.admin_view(self.download_view)
        return [
            path("<uuid:pk>/link/", link, name="accounting_accountingexport_link"),
            path("download/", download, name="accounting_accountingexport_download"),
            *super().get_urls(),
        ]

    def link_view(self, request: HttpRequest, pk: Any) -> HttpResponse:
        """Send the user to a signed link that is theirs only and stops working after a while."""
        export = get_object_or_404(AccountingExport.objects.defer("content"), pk=pk)
        token = services.make_link_token(export, user=request.user)
        url = reverse("admin:accounting_accountingexport_download")
        return HttpResponseRedirect(f"{url}?token={token}")

    def download_view(self, request: HttpRequest) -> HttpResponse:
        export = services.open_link(request.GET.get("token", ""), user=request.user)
        response = HttpResponse(bytes(export.content or b""), content_type="application/zip")
        response["Content-Disposition"] = f'attachment; filename="{export.filename}"'
        response["Cache-Control"] = "private, no-store"
        return response
