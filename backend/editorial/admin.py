"""WhatsApp and the social media pages in Django admin. Other content is in Wagtail."""

from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from unfold.admin import ModelAdmin, TabularInline

from accounts.rbac import has_permission
from audit.services import record_audit_event
from editorial.models import SocialLink, SocialSettings


class ContentStaffMixin:
    """Staff who manage content may open and edit it, as in the content API."""

    def _allowed(self, request: HttpRequest) -> bool:
        return has_permission(request.user, "accounts.manage_content")

    def has_module_permission(self, request: HttpRequest) -> bool:
        return self._allowed(request) or super().has_module_permission(request)  # type: ignore[misc]

    def has_view_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return self._allowed(request) or super().has_view_permission(request, obj)  # type: ignore[misc]

    def has_add_permission(self, request: HttpRequest, *obj: Any) -> bool:
        # An inline is asked with the record, a screen without it.
        return self._allowed(request) or super().has_add_permission(request, *obj)  # type: ignore[misc]

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return self._allowed(request) or super().has_change_permission(request, obj)  # type: ignore[misc]

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return self._allowed(request) or super().has_delete_permission(request, obj)  # type: ignore[misc]


class SocialLinkInline(ContentStaffMixin, TabularInline):
    model = SocialLink
    extra = 0
    fields = ("network", "name", "address", "is_active", "position")


def _described(settings: SocialSettings) -> dict[str, Any]:
    return {
        "whatsapp": [
            settings.whatsapp_visible, settings.whatsapp_number, settings.whatsapp_message,
        ],
        "pages": [
            [link.label, link.address, link.is_active, link.position]
            for link in SocialLink.objects.filter(settings=settings)
        ],
    }


@admin.register(SocialSettings)
class SocialSettingsAdmin(ContentStaffMixin, ModelAdmin):
    """One record for the whole shop: the list leads straight to it."""

    inlines = [SocialLinkInline]
    fieldsets = (
        (
            "WhatsApp",
            {
                "description": "A change shows on the shop within a minute.",
                "fields": ("whatsapp_visible", "whatsapp_number", "whatsapp_message"),
            },
        ),
    )

    def has_add_permission(self, request: HttpRequest, *obj: Any) -> bool:
        return super().has_add_permission(request) and not SocialSettings.objects.exists()

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def changelist_view(self, request: HttpRequest, extra_context: Any = None) -> HttpResponse:
        if not self.has_view_permission(request):
            return super().changelist_view(request, extra_context)  # refuses
        first = SocialSettings.objects.first()
        if first is None:
            return redirect("admin:editorial_socialsettings_add")
        return redirect("admin:editorial_socialsettings_change", first.pk)

    @transaction.atomic
    def save_related(self, request: HttpRequest, form: Any, formsets: Any, change: bool) -> None:
        """Audits WhatsApp and the pages together: customers are sent to these addresses."""
        before = form.initial if change else {}
        pages = _described(form.instance)["pages"] if change else []
        super().save_related(request, form, formsets, change)
        new = _described(form.instance)
        names = ("whatsapp_visible", "whatsapp_number", "whatsapp_message")
        old = {"whatsapp": [before.get(name) for name in names], "pages": pages}
        if new != old:
            record_audit_event(
                action="update" if change else "create",
                model_name="editorial.SocialSettings",
                object_id=str(form.instance.pk),
                actor=request.user,
                old_values=old if change else {},
                new_values=new,
            )
