"""Staff roles open their own Django admin screens, and only as far as their work needs (PROD-080).

Rules, from `accounts.rbac.ROLE_ADMIN_ACCESS`:
- a role sees the tables of its apps, and adds or changes them only where its access is "edit";
- append-only, temporary and counter tables are view-only for every role;
- no role deletes anything: setup data is switched off instead (docs/_source/table_purposes.txt).
Only Django superusers keep delete.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.test import Client

from accounts.rbac import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_ADMIN_ACCESS,
    ROLE_CONTENT_EDITOR,
    ROLE_CUSTOMER,
    ROLE_FINANCE,
    ROLE_INVENTORY_MANAGER,
    ROLE_MANUFACTURING_OPERATOR,
    ROLE_MARKETING,
    ROLE_ORDER_MANAGER,
    ROLE_PRODUCT_MANAGER,
    ROLE_QUOTATION_MANAGER,
    ROLE_SUPPORT_AGENT,
    ensure_rbac_groups,
    view_only_models,
)
from accounts.services import register_user

User = get_user_model()
pytestmark = pytest.mark.django_db
TABLE_PURPOSES = Path(__file__).resolve().parents[3] / "docs" / "_source" / "table_purposes.txt"


def _staff(role: str) -> Client:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email=f"{role.lower().replace(' ', '_')}@example.com",
        password="StrongPassword123!",
        is_staff=True,
        is_email_verified=True,
    )
    user.groups.add(Group.objects.get(name=role))
    client = Client()
    client.force_login(user)
    return client


def _codes(role: str) -> set[str]:
    group = Group.objects.get(name=role)
    return {
        f"{app}.{code}"
        for app, code in group.permissions.values_list("content_type__app_label", "codename")
    }


@pytest.mark.parametrize(
    ("role_name", "allowed_url", "forbidden_url"),
    [
        (ROLE_PRODUCT_MANAGER, "/admin/catalog/product/", "/admin/promotions/coupon/"),
        (ROLE_INVENTORY_MANAGER, "/admin/inventory/warehouse/", "/admin/catalog/product/"),
        (ROLE_ORDER_MANAGER, "/admin/orders/order/", "/admin/cms/page/"),
        (ROLE_QUOTATION_MANAGER, "/admin/quotations/quoterequest/", "/admin/promotions/coupon/"),
        (
            ROLE_MANUFACTURING_OPERATOR,
            "/admin/manufacturing/printjob/",
            "/admin/promotions/coupon/",
        ),
        (ROLE_FINANCE, "/admin/invoices/invoice/", "/admin/cms/page/"),
        (ROLE_SUPPORT_AGENT, "/admin/support/supportticket/", "/admin/promotions/coupon/"),
        (ROLE_MARKETING, "/admin/promotions/coupon/", "/admin/support/supportticket/"),
        (ROLE_CONTENT_EDITOR, "/admin/cms/page/", "/admin/orders/order/"),
        (ROLE_ADMIN, "/admin/accounts/user/", None),
    ],
)
def test_staff_roles_access_own_admin_without_superuser(
    role_name: str, allowed_url: str, forbidden_url: str | None
) -> None:
    client = _staff(role_name)
    res = client.get(allowed_url)
    assert res.status_code == 200, f"{role_name} failed to open {allowed_url}: {res.status_code}"
    if forbidden_url:
        assert client.get(forbidden_url).status_code == 403, f"{role_name} opened {forbidden_url}"


def test_no_role_can_delete_through_the_admin() -> None:
    ensure_rbac_groups()
    deletes = {role: sorted(c for c in _codes(role) if ".delete_" in c) for role in ALL_ROLES}
    assert deletes == {role: [] for role in ALL_ROLES}


def test_view_only_tables_cannot_be_added_or_changed_by_any_role() -> None:
    ensure_rbac_groups()
    for role in ALL_ROLES:
        for label in view_only_models():
            app, model = label.lower().split(".")
            for action in ("add", "change"):
                assert f"{app}.{action}_{model}" not in _codes(role), (role, label, action)


def test_view_only_tables_follow_the_documented_lifecycle() -> None:
    """Append-only (L) and temporary (X) tables of the documentation are all view-only."""
    documented = set()
    for line in TABLE_PURPOSES.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or "|" not in line:
            continue
        label, _, lifecycle = (part.strip() for part in line.split("|")[:3])
        app = label.split(".")[0]
        staff_apps = set(ROLE_ADMIN_ACCESS[ROLE_ADMIN])
        if lifecycle[:1] in ("L", "X") and app in staff_apps:
            documented.add(label)
    assert documented <= view_only_models()
    for label in view_only_models():
        apps.get_model(label)  # raises LookupError for a name that does not exist


def test_finance_reads_invoices_and_tax_but_changes_neither() -> None:
    ensure_rbac_groups()
    codes = _codes(ROLE_FINANCE)
    assert {"invoices.view_invoice", "invoices.view_invoicecounter", "tax.view_taxrate"} <= codes
    assert "invoices.change_invoicecounter" not in codes
    assert "tax.change_taxrate" not in codes
    client = _staff(ROLE_FINANCE)
    assert client.get("/admin/tax/taxrate/").status_code == 200
    assert client.get("/admin/tax/taxrate/add/").status_code == 403


def test_tax_records_belong_to_the_product_manager_as_in_the_api() -> None:
    ensure_rbac_groups()
    assert {"tax.add_taxrate", "tax.change_varianttaxmapping"} <= _codes(ROLE_PRODUCT_MANAGER)


def test_support_reads_returns_but_does_not_set_the_return_policy() -> None:
    ensure_rbac_groups()
    codes = _codes(ROLE_SUPPORT_AGENT)
    assert "returns.view_warrantyclaim" in codes
    assert "returns.change_returnpolicysettings" not in codes


def test_the_operator_reads_print_files_but_does_not_change_print_settings() -> None:
    ensure_rbac_groups()
    codes = _codes(ROLE_MANUFACTURING_OPERATOR)
    assert {"manufacturing.change_printjob", "printing.view_printmaterial"} <= codes
    assert "printing.change_printmaterial" not in codes


def test_customers_hold_no_admin_permission() -> None:
    ensure_rbac_groups()
    assert _codes(ROLE_CUSTOMER) == {"accounts.browse_shop"}


def test_customer_registration_leaves_the_roles_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("accounts.services._send_verification_email", lambda _u: "tok")
    ensure_rbac_groups()
    support = Group.objects.get(name=ROLE_SUPPORT_AGENT)
    extra = Permission.objects.get(codename="view_auditlog", content_type__app_label="accounts")
    support.permissions.add(extra)

    register_user(email="newcustomer@example.com", password="StrongPassword123!")

    assert support.permissions.filter(pk=extra.pk).exists()


def test_each_deploy_sets_the_roles_back_to_the_code() -> None:
    """Rights removed from the code also leave the groups; extras belong on the person."""
    ensure_rbac_groups()
    support = Group.objects.get(name=ROLE_SUPPORT_AGENT)
    stray = Permission.objects.get(codename="delete_supportticket")
    support.permissions.add(stray)

    call_command("migrate", verbosity=0)  # runs after every deploy

    assert not support.permissions.filter(pk=stray.pk).exists()
    assert support.permissions.filter(codename="view_supportticket").exists()
