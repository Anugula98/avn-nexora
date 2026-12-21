"""The admin home is the seller portal: each role sees the cards it works with."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Group

from accounts.models import User
from accounts.rbac import (
    ROLE_CONTENT_EDITOR,
    ROLE_FINANCE,
    ROLE_INVENTORY_MANAGER,
    ROLE_ORDER_MANAGER,
    ensure_rbac_groups,
)
from checkout.models import Seller
from checkout.sellers import get_default_seller
from common.testing import give_stock, make_variant

pytestmark = pytest.mark.django_db


def _home(client, role: str):
    ensure_rbac_groups()
    user = User.objects.create_user(email="home@avnnexora.in", password="x", is_staff=True)
    user.groups.add(Group.objects.get(name=role))
    client.force_login(user)
    session = client.session
    session["two_step"] = "done"
    session.save()
    page = client.get("/admin/")
    assert page.status_code == 200
    return page


def test_finance_sees_the_seller_without_bank_numbers(client) -> None:
    seller = get_default_seller()
    Seller.objects.filter(pk=seller.pk).update(pan="AABCA0000A", bank_details="A/C 123456789")
    page = _home(client, ROLE_FINANCE)
    assert page.context["avn_seller"]["has_bank_details"] is True
    html = page.content.decode()
    assert "Bank details: entered" in html and "123456789" not in html and "AABCA0000A" not in html
    assert "avn_godowns" not in page.context and "avn_to_ship" not in page.context


def test_inventory_sees_stock_per_godown(client) -> None:
    variant = make_variant()
    give_stock(variant.pk, 5)
    page = _home(client, ROLE_INVENTORY_MANAGER)
    assert [row["on_hand"] for row in page.context["avn_godowns"]] == [5]
    assert "avn_seller" not in page.context
    assert any(link["href"] == "/admin/scan/" for link in page.context["avn_quick_links"])


def test_orders_see_what_to_ship_and_others_see_no_cards(client) -> None:
    assert _home(client, ROLE_ORDER_MANAGER).context["avn_to_ship"] == 0
    User.objects.filter(email="home@avnnexora.in").delete()
    page = _home(client, ROLE_CONTENT_EDITOR)
    assert "avn_seller" not in page.context and "avn_godowns" not in page.context
