"""Scanning a barcode or SKU in Django admin shows the product and its stock per godown."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Group

from accounts.models import User
from accounts.rbac import ROLE_CONTENT_EDITOR, ROLE_INVENTORY_MANAGER, ensure_rbac_groups
from common.testing import give_stock, make_variant
from labels.models import BarcodeIdentifier

pytestmark = pytest.mark.django_db
URL = "/admin/scan/"


def _login(client, role: str) -> None:
    ensure_rbac_groups()
    email = f"{role[:5].lower()}@avnnexora.in"
    user = User.objects.create_user(email=email, password="x", is_staff=True)
    user.groups.add(Group.objects.get(name=role))
    client.force_login(user)
    session = client.session
    session["two_step"] = "done"
    session.save()


def test_a_scanned_barcode_shows_stock_per_godown(client) -> None:
    variant = make_variant()
    give_stock(variant.pk, 7)
    BarcodeIdentifier.objects.create(
        variant_id=variant.pk, value="8901234567897", barcode_type="ean13"
    )
    _login(client, ROLE_INVENTORY_MANAGER)
    page = client.get(URL, {"code": "8901234567897"})
    assert page.status_code == 200
    result = page.context["result"]
    assert result["id"] == variant.pk and result["on_hand"] == 7
    assert [row["on_hand"] for row in result["godowns"]] == [7]
    assert variant.sku.encode() in page.content


def test_a_sku_works_too_and_nothing_found_says_so(client) -> None:
    variant = make_variant()
    _login(client, ROLE_INVENTORY_MANAGER)
    assert client.get(URL, {"code": variant.sku}).context["result"]["id"] == variant.pk
    page = client.get(URL, {"code": "NO-SUCH-CODE"})
    assert page.context["result"] is None and b"Nothing found" in page.content


def test_roles_without_stock_rights_are_refused(client) -> None:
    _login(client, ROLE_CONTENT_EDITOR)
    assert client.get(URL).status_code == 403


def test_customers_go_to_the_login(client) -> None:
    client.force_login(User.objects.create_user(email="cust@avnnexora.in", password="x"))
    assert client.get(URL).status_code == 302
