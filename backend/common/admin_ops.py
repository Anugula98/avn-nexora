"""Shared Django admin pieces for staff operations (staff work happens in Django admin).

`StaffRBACMixin` lets staff use a model's admin with the same named RBAC permissions the API uses
(``accounts.manage_order`` and so on), and gates admin actions on them via
``@admin.action(permissions=["manage_order"])``.

`LockedRecordsMixin` is for records that only the services may write:
no adding, deleting, CSV import, or editing fields by hand (except `editable_fields`), so a status
or amount can never change without the stock, shipment, refund and audit work that goes with it.
"""

from __future__ import annotations

from typing import Any

from django.http import HttpRequest

from accounts.rbac import has_permission


class StaffRBACMixin:
    #: Named permissions (any of them) that let staff open this admin, besides Django's own.
    view_permissions: tuple[str, ...] = ()

    def _has_any(self, request: HttpRequest, perms: tuple[str, ...]) -> bool:
        return any(has_permission(request.user, p) for p in perms)

    def has_view_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return super().has_view_permission(request, obj) or self._has_any(  # type: ignore[misc]
            request, self.view_permissions
        )

    def has_module_permission(self, request: HttpRequest) -> bool:
        return super().has_module_permission(request) or self._has_any(  # type: ignore[misc]
            request, self.view_permissions
        )

    # Used by @admin.action(permissions=[...]).
    def has_manage_order_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, "accounts.manage_order")

    def has_manage_finance_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, "accounts.manage_finance")

    def has_manage_manufacturing_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, "accounts.manage_manufacturing")

    def has_manage_support_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, "accounts.manage_support")

    def has_manage_quotation_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, "accounts.manage_quotation")

    def has_manage_product_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, "accounts.manage_product")

    def has_manage_inventory_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, "accounts.manage_inventory")

    def has_manage_marketing_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, "accounts.manage_marketing")

    def has_manage_content_permission(self, request: HttpRequest) -> bool:
        return has_permission(request.user, "accounts.manage_content")


class LockedRecordsMixin:
    #: Fields staff may still edit by hand (empty: the record is view-only).
    editable_fields: tuple[str, ...] = ()

    def has_add_permission(self, request: HttpRequest | None, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest | None, obj: Any = None) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest | None, obj: Any = None) -> bool:
        if not self.editable_fields or request is None:
            return False
        return bool(
            super().has_change_permission(request, obj)  # type: ignore[misc]
            or StaffRBACMixin._has_any(self, request, getattr(self, "view_permissions", ()))  # type: ignore[arg-type]
        )

    def get_readonly_fields(self, request: HttpRequest | None, obj: Any = None) -> list[str]:
        model = self.model  # type: ignore[attr-defined]
        return [f.name for f in model._meta.fields if f.name not in self.editable_fields]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return 0, [
            "Import is turned off here: these records are written only by the actions, which "
            "follow the rules."
        ]


class LockedFieldsMixin:
    """For records staff may edit, except fields that only a service may change.

    No CSV import either: it would write those fields past the service.
    """

    locked_fields: tuple[str, ...] = ()

    def get_readonly_fields(self, request: HttpRequest, obj: Any = None) -> list[str]:
        shown = list(super().get_readonly_fields(request, obj))  # type: ignore[misc]
        return [*shown, *(f for f in self.locked_fields if f not in shown)]

    def has_import_csv_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return 0, ["Import is turned off here: use the actions, which follow the rules."]


class ReadOnlyInlineMixin:
    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


def show_unconnected_price_screens(request: Any = None) -> bool:
    """Price lists, tiers and tax mappings: the checkout does not read them yet (PROD-093)."""
    from django.conf import settings

    return bool(settings.SHOW_UNCONNECTED_PRICE_SCREENS)


class UnconnectedScreenMixin:
    """Keeps a screen off the menu and the admin home while the shop ignores its data.

    Owner 2026-12-21 (PROD-093): staff must not set prices or rates that never apply. The rows
    stay, and the screen opens by its address; SHOW_UNCONNECTED_PRICE_SCREENS shows it again.
    """

    def has_module_permission(self, request: HttpRequest) -> bool:
        return show_unconnected_price_screens(request) and super().has_module_permission(  # type: ignore[misc]
            request
        )
