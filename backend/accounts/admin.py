from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.contrib.auth.hashers import identify_hasher
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from accounts.models import Address, User
from common.admin_mixins import CSVAdminMixin


@admin.register(User)
class UserAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("email", "full_name", "phone", "is_staff", "is_active", "is_superuser")
    list_filter = ("is_staff", "is_active", "is_superuser")
    search_fields = ("email", "full_name", "phone")
    readonly_fields = ("last_login",)
    exclude = ("mfa_secret",)
    #: Whoever can set these can give themselves any access, so only superusers may.
    access_fields = ("is_superuser", "is_staff", "groups", "user_permissions", "mfa_enabled")

    def get_readonly_fields(self, request: HttpRequest, obj: Any = None) -> list[str]:
        fields = list(super().get_readonly_fields(request, obj))
        return fields if request.user.is_superuser else [*fields, *self.access_fields]

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        if getattr(obj, "is_superuser", False) and not request.user.is_superuser:
            return False  # changing its email or password would be taking it over
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        if getattr(obj, "is_superuser", False) and not request.user.is_superuser:
            return False
        return super().has_delete_permission(request, obj)

    def has_import_csv_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return bool(request.user.is_superuser)  # a file can set the access fields

    def save_model(self, request: HttpRequest, obj: User, form: Any, change: bool) -> None:
        if obj.email:
            obj.email = obj.email.strip().lower()
        if obj.password:
            try:
                identify_hasher(obj.password)
            except ValueError:
                obj.set_password(obj.password)
        if obj.is_superuser and not obj.is_staff:
            obj.is_staff = True
        super().save_model(request, obj, form, change)


@admin.register(Address)
class AddressAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("user", "label", "recipient_name", "phone", "line1")
    search_fields = ("user__email", "recipient_name", "phone", "line1")
