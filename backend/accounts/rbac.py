from __future__ import annotations

from typing import Any

from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

ROLE_SUPER_ADMIN = "Super Admin"
ROLE_ADMIN = "Admin"
ROLE_PRODUCT_MANAGER = "Product Manager"
ROLE_INVENTORY_MANAGER = "Inventory Manager"
ROLE_ORDER_MANAGER = "Order Manager"
ROLE_QUOTATION_MANAGER = "Quotation Manager"
ROLE_MANUFACTURING_OPERATOR = "Manufacturing Operator"
ROLE_FINANCE = "Finance"
ROLE_SUPPORT_AGENT = "Support Agent"
ROLE_MARKETING = "Marketing"
ROLE_CONTENT_EDITOR = "Content Editor"
ROLE_CUSTOMER = "Customer"

ALL_ROLES: tuple[str, ...] = (
    ROLE_SUPER_ADMIN,
    ROLE_ADMIN,
    ROLE_PRODUCT_MANAGER,
    ROLE_INVENTORY_MANAGER,
    ROLE_ORDER_MANAGER,
    ROLE_QUOTATION_MANAGER,
    ROLE_MANUFACTURING_OPERATOR,
    ROLE_FINANCE,
    ROLE_SUPPORT_AGENT,
    ROLE_MARKETING,
    ROLE_CONTENT_EDITOR,
    ROLE_CUSTOMER,
)

CUSTOM_PERMISSIONS: list[tuple[str, str]] = [
    ("manage_user", "Can create, edit, and manage users and roles"),
    ("view_auditlog", "Can view audit logs"),
    ("manage_featureflag", "Can view and toggle feature flags"),
    ("manage_product", "Can manage catalog products"),
    ("manage_inventory", "Can manage warehouse stock"),
    ("manage_order", "Can manage customer orders"),
    ("manage_quotation", "Can manage custom print quotations"),
    ("manage_manufacturing", "Can manage manufacturing print jobs"),
    ("manage_finance", "Can manage financial records and GST"),
    ("manage_support", "Can manage customer support tickets"),
    ("manage_marketing", "Can manage campaigns and promotions"),
    ("manage_content", "Can manage editorial content"),
    ("browse_shop", "Can browse storefront and manage own account"),
]

ROLE_PERMISSIONS: dict[str, list[str]] = {
    ROLE_SUPER_ADMIN: [codename for codename, _ in CUSTOM_PERMISSIONS],
    ROLE_ADMIN: [codename for codename, _ in CUSTOM_PERMISSIONS],
    ROLE_PRODUCT_MANAGER: ["manage_product", "browse_shop"],
    ROLE_INVENTORY_MANAGER: ["manage_inventory", "browse_shop"],
    ROLE_ORDER_MANAGER: ["manage_order", "browse_shop"],
    ROLE_QUOTATION_MANAGER: ["manage_quotation", "browse_shop"],
    ROLE_MANUFACTURING_OPERATOR: ["manage_manufacturing", "browse_shop"],
    ROLE_FINANCE: ["manage_finance", "browse_shop"],
    ROLE_SUPPORT_AGENT: ["manage_support", "browse_shop"],
    ROLE_MARKETING: ["manage_marketing", "browse_shop"],
    ROLE_CONTENT_EDITOR: ["manage_content", "browse_shop"],
    ROLE_CUSTOMER: ["browse_shop"],
}

ROLE_ADMIN_APPS: dict[str, tuple[str, ...]] = {
    ROLE_SUPER_ADMIN: (
        "accounts",
        "accounting",
        "audit",
        "b2b",
        "catalog",
        "checkout",
        "cms",
        "common",
        "editorial",
        "events",
        "inventory",
        "invoices",
        "manufacturing",
        "media_master",
        "notifications",
        "orders",
        "payments",
        "pricing",
        "printing",
        "promotions",
        "quotations",
        "returns",
        "shipping",
        "support",
        "tax",
    ),
    ROLE_ADMIN: (
        "accounts",
        "accounting",
        "audit",
        "b2b",
        "catalog",
        "checkout",
        "cms",
        "common",
        "editorial",
        "events",
        "inventory",
        "invoices",
        "manufacturing",
        "media_master",
        "notifications",
        "orders",
        "payments",
        "pricing",
        "printing",
        "promotions",
        "quotations",
        "returns",
        "shipping",
        "support",
        "tax",
    ),
    ROLE_PRODUCT_MANAGER: ("catalog", "media_master", "pricing"),
    ROLE_INVENTORY_MANAGER: ("inventory",),
    ROLE_ORDER_MANAGER: ("orders", "shipping", "returns"),
    ROLE_QUOTATION_MANAGER: ("quotations", "printing", "b2b"),
    ROLE_MANUFACTURING_OPERATOR: ("manufacturing", "printing"),
    ROLE_FINANCE: ("accounting", "invoices", "payments", "tax", "checkout"),
    ROLE_SUPPORT_AGENT: ("support", "returns"),
    ROLE_MARKETING: ("promotions",),
    ROLE_CONTENT_EDITOR: ("cms", "editorial"),
    ROLE_CUSTOMER: (),
}

MFA_REQUIRED_ROLES: tuple[str, ...] = (
    ROLE_SUPER_ADMIN,
    ROLE_ADMIN,
    ROLE_FINANCE,
    ROLE_ORDER_MANAGER,
    ROLE_QUOTATION_MANAGER,
    ROLE_SUPPORT_AGENT,
)


def user_requires_mfa(user: Any) -> bool:
    """Return True if user holds a staff role that handles money or customer data."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    return bool(user.groups.filter(name__in=MFA_REQUIRED_ROLES).exists())


def ensure_rbac_groups() -> None:
    """Create all RBAC groups and ensure their named and Django admin permissions exist.

    Uses ``permissions.add`` rather than ``permissions.set`` so permissions added manually
    to a group are never wiped out.
    """
    from accounts.models import User

    content_type = ContentType.objects.get_for_model(User)
    perms_by_codename: dict[str, Permission] = {}

    for codename, name in CUSTOM_PERMISSIONS:
        perm, _ = Permission.objects.get_or_create(
            codename=codename,
            content_type=content_type,
            defaults={"name": name},
        )
        perms_by_codename[codename] = perm

    for role_name in ALL_ROLES:
        group, _ = Group.objects.get_or_create(name=role_name)
        codenames = ROLE_PERMISSIONS.get(role_name, [])
        to_add = [perms_by_codename[c] for c in codenames if c in perms_by_codename]
        admin_apps = ROLE_ADMIN_APPS.get(role_name, ())
        if admin_apps:
            to_add.extend(Permission.objects.filter(content_type__app_label__in=admin_apps))
        if to_add:
            group.permissions.add(*to_add)


def has_permission(user: Any, perm_codename: str | None) -> bool:
    """Check whether a user holds an explicit named permission. Default deny if unset."""
    if not perm_codename:
        return False
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if not getattr(user, "is_active", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    full_perm = perm_codename if "." in perm_codename else f"accounts.{perm_codename}"
    return bool(user.has_perm(full_perm))


class RBACPermission(BasePermission):
    """DRF permission class with strict default-deny when required_permission is omitted."""

    message = "You do not have permission to perform this action."

    def has_permission(self, request: Request, view: APIView) -> bool:
        required_perm = getattr(view, "required_permission", None)
        if not required_perm:
            return False
        return has_permission(request.user, required_perm)
