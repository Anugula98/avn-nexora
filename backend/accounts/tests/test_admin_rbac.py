from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import Client

from accounts.rbac import (
    ROLE_ADMIN,
    ROLE_CONTENT_EDITOR,
    ROLE_FINANCE,
    ROLE_INVENTORY_MANAGER,
    ROLE_MANUFACTURING_OPERATOR,
    ROLE_MARKETING,
    ROLE_ORDER_MANAGER,
    ROLE_PRODUCT_MANAGER,
    ROLE_QUOTATION_MANAGER,
    ROLE_SUPPORT_AGENT,
    ensure_rbac_groups,
)
from accounts.services import register_user

User = get_user_model()


@pytest.mark.django_db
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
):
    ensure_rbac_groups()
    staff = User.objects.create_user(
        email=f"{role_name.lower().replace(' ', '_')}@example.com",
        password="StrongPassword123!",
        is_staff=True,
        is_superuser=False,
        is_email_verified=True,
    )
    staff.groups.add(Group.objects.get(name=role_name))

    client = Client()
    client.force_login(staff)

    res = client.get(allowed_url)
    assert res.status_code == 200, f"{role_name} failed to open {allowed_url}: {res.status_code}"

    if forbidden_url:
        denied = client.get(forbidden_url)
        assert denied.status_code == 403, f"{role_name} unexpectedly accessed {forbidden_url}"


@pytest.mark.django_db
def test_customer_registration_does_not_reset_staff_group_permissions(monkeypatch):
    monkeypatch.setattr("accounts.services._send_verification_email", lambda _u: "tok")
    ensure_rbac_groups()

    support_group = Group.objects.get(name=ROLE_SUPPORT_AGENT)
    extra_perm = Permission.objects.get(
        codename="view_auditlog", content_type__app_label="accounts"
    )
    support_group.permissions.add(extra_perm)
    assert support_group.permissions.filter(pk=extra_perm.pk).exists()

    register_user(email="newcustomer@example.com", password="StrongPassword123!")

    support_group.refresh_from_db()
    assert support_group.permissions.filter(pk=extra_perm.pk).exists()
    assert support_group.permissions.filter(codename="view_supportticket").exists()
