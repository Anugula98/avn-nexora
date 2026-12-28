from __future__ import annotations

from typing import Any

from django.apps import apps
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
    ("manage_labels", "Can design, publish and assign barcodes and label layouts"),
    ("print_labels", "Can make and print label jobs"),
    ("browse_shop", "Can browse storefront and manage own account"),
]

ROLE_PERMISSIONS: dict[str, list[str]] = {
    ROLE_SUPER_ADMIN: [codename for codename, _ in CUSTOM_PERMISSIONS],
    ROLE_ADMIN: [codename for codename, _ in CUSTOM_PERMISSIONS],
    ROLE_PRODUCT_MANAGER: ["manage_product", "manage_labels", "print_labels", "browse_shop"],
    ROLE_INVENTORY_MANAGER: ["manage_inventory", "print_labels", "browse_shop"],
    ROLE_ORDER_MANAGER: ["manage_order", "browse_shop"],
    ROLE_QUOTATION_MANAGER: ["manage_quotation", "browse_shop"],
    ROLE_MANUFACTURING_OPERATOR: ["manage_manufacturing", "browse_shop"],
    ROLE_FINANCE: ["manage_finance", "browse_shop"],
    ROLE_SUPPORT_AGENT: ["manage_support", "browse_shop"],
    ROLE_MARKETING: ["manage_marketing", "browse_shop"],
    ROLE_CONTENT_EDITOR: ["manage_content", "browse_shop"],
    ROLE_CUSTOMER: ["browse_shop"],
}

_ALL_STAFF_APPS: tuple[str, ...] = (
    "accounts",
    "accounting",
    "audit",
    "b2b",
    "banners",
    "catalog",
    "checkout",
    "cms",
    "common",
    "editorial",
    "events",
    "inventory",
    "invoices",
    "labelprint",
    "labels",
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
    "reviews",
    "shipping",
    "support",
    "tax",
)

EDIT = "edit"  # view, add and change
VIEW = "view"

#: Django admin access of each role, per app. No role may delete: setup data is switched off
#: instead, and business records are kept (docs/_source/table_purposes.txt). Superusers keep
#: delete. Screens that check a named permission (see common.admin_ops) work besides these.
ROLE_ADMIN_ACCESS: dict[str, dict[str, str]] = {
    ROLE_SUPER_ADMIN: dict.fromkeys(_ALL_STAFF_APPS, EDIT),
    ROLE_ADMIN: dict.fromkeys(_ALL_STAFF_APPS, EDIT),
    ROLE_PRODUCT_MANAGER: {
        "catalog": EDIT,
        "labels": EDIT,
        "media_master": EDIT,
        "pricing": EDIT,
        "reviews": EDIT,
        "tax": EDIT,
    },
    ROLE_INVENTORY_MANAGER: {"inventory": EDIT},
    ROLE_ORDER_MANAGER: {"orders": EDIT, "shipping": EDIT, "returns": EDIT},
    ROLE_QUOTATION_MANAGER: {"quotations": EDIT, "printing": EDIT, "b2b": EDIT},
    ROLE_MANUFACTURING_OPERATOR: {"manufacturing": EDIT, "printing": VIEW},
    ROLE_FINANCE: {
        "accounting": EDIT,
        "invoices": EDIT,
        "payments": EDIT,
        "checkout": EDIT,
        "tax": VIEW,
    },
    ROLE_SUPPORT_AGENT: {"support": EDIT, "returns": VIEW, "reviews": EDIT},
    ROLE_MARKETING: {"promotions": EDIT, "banners": EDIT},
    ROLE_CONTENT_EDITOR: {"cms": EDIT, "editorial": EDIT, "banners": EDIT},
    ROLE_CUSTOMER: {},
}

#: Tables that no role adds or changes by hand: append-only ledgers (L) and temporary records (X)
#: of docs/_source/table_purposes.txt, and the invoice number counter, whose edit would repeat
#: invoice numbers. The services write them. The frozen old stock tables are added by
#: ``view_only_models()``: only inventory's compatibility layer may name them.
VIEW_ONLY_MODELS: frozenset[str] = frozenset(
    {
        "accounting.AccountingExport",
        "audit.AuditLog",
        "catalog.StockAlert",
        "catalog.VariantPrice",
        "checkout.CheckoutSession",
        "events.DomainEvent",
        "inventory.InventoryMovement",
        "inventory.InventoryReservation",
        "invoices.CreditNote",
        "invoices.Invoice",
        "invoices.InvoiceCounter",
        "labelprint.AgentNonce",
        "labelprint.PrintTask",
        "labels.BarcodeCounter",
        "labels.LabelJobItem",
        "labels.LabelPrintEvent",
        "pricing.PriceHistory",
        "printing.ModelFile",
    }
)


#: The abstract base in inventory/models.py whose save() and delete() always refuse.
_FROZEN_BASE = "_FrozenLegacyStockModel"


def view_only_models() -> frozenset[str]:
    """VIEW_ONLY_MODELS plus every table that inventory has frozen."""
    frozen = {
        model._meta.label
        for model in apps.get_app_config("inventory").get_models()
        if any(base.__name__ == _FROZEN_BASE for base in model.__mro__)
    }
    return VIEW_ONLY_MODELS | frozen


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


def _admin_permissions(role_name: str) -> list[Permission]:
    """The Django table permissions a role holds, following ROLE_ADMIN_ACCESS."""
    access = ROLE_ADMIN_ACCESS.get(role_name, {})
    if not access:
        return []
    view_only = {label.lower() for label in view_only_models()}
    found = []
    for perm in Permission.objects.filter(content_type__app_label__in=access).select_related(
        "content_type"
    ):
        app, model = perm.content_type.app_label, perm.content_type.model
        action = perm.codename.split("_", 1)[0]
        if action == "view" and perm.codename == f"view_{model}":
            found.append(perm)
        elif (
            action in ("add", "change")
            and perm.codename == f"{action}_{model}"
            and access[app] == EDIT
            and f"{app}.{model}" not in view_only
        ):
            found.append(perm)
    if "banners" in access:
        # Banners are edited in Wagtail. This only opens its admin: pages need Wagtail's own groups.
        found.extend(
            Permission.objects.filter(
                content_type__app_label="wagtailadmin", codename="access_admin"
            )
        )
    return found


def ensure_rbac_groups() -> None:
    """Create every role and give it exactly the permissions this file defines.

    Runs after every ``migrate`` (see accounts.apps), so a right removed here also leaves the
    groups. Give a person an extra right on their own user, not on their group.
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
        named = [perms_by_codename[c] for c in codenames if c in perms_by_codename]
        group.permissions.set([*named, *_admin_permissions(role_name)])


def role_group(role_name: str) -> Group:
    """The group of a role, creating the roles first if they do not exist yet."""
    group = Group.objects.filter(name=role_name).first()
    if group is None:
        ensure_rbac_groups()
        group = Group.objects.get(name=role_name)
    return group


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
