"""The Django admin sidebar reaches the label screens, for the staff who may use them."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import Client

from accounts.models import User
from accounts.rbac import (
    ROLE_ADMIN,
    ROLE_INVENTORY_MANAGER,
    ROLE_MARKETING,
    ROLE_PRODUCT_MANAGER,
    ensure_rbac_groups,
)
from common.flags import set_flag

pytestmark = pytest.mark.django_db


def _sidebar(role: str) -> str:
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
    page = client.get("/admin/")
    assert page.status_code == 200
    return page.content.decode()


@pytest.fixture(autouse=True)
def _shop(settings):
    settings.FRONTEND_URL = "https://shop.example"
    cache.clear()
    yield
    cache.clear()


def test_product_manager_sees_the_shop_screens_and_the_label_tables() -> None:
    set_flag("label_management", True)
    html = _sidebar(ROLE_PRODUCT_MANAGER)
    assert 'href="https://shop.example/admin/labels"' in html
    assert 'href="https://shop.example/admin/labels/printers"' in html
    assert 'href="/admin/labels/labeltemplate/"' in html
    assert 'href="/admin/labels/barcodeidentifier/"' in html


def test_admin_also_sees_the_print_queue_tables() -> None:
    set_flag("label_management", True)
    html = _sidebar(ROLE_ADMIN)
    assert 'href="/admin/labelprint/printtask/"' in html
    assert 'href="/admin/labelprint/printagent/"' in html


def test_inventory_manager_sees_the_shop_screens_but_no_label_tables() -> None:
    set_flag("label_management", True)
    html = _sidebar(ROLE_INVENTORY_MANAGER)
    assert 'href="https://shop.example/admin/labels"' in html
    assert 'href="/admin/labels/labeltemplate/"' not in html
    assert 'href="/admin/labelprint/printtask/"' not in html


def test_no_shop_links_while_the_flag_is_off_or_for_other_staff() -> None:
    set_flag("label_management", False)
    assert "shop.example/admin/labels" not in _sidebar(ROLE_PRODUCT_MANAGER)
    set_flag("label_management", True)
    cache.clear()
    assert "shop.example/admin/labels" not in _sidebar(ROLE_MARKETING)
