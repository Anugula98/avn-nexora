"""P1.2: every order records the sales channel it came through."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_ORDER_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from cart.models import Cart
from cart.services import add_or_update_cart_item
from common.testing import make_order, make_variant
from inventory.models import Warehouse
from inventory.services import adjust_stock
from orders.models import Order, SalesChannel
from orders.services import (
    create_order_from_cart,
    create_order_from_quote,
    get_default_channel,
    list_orders_for_user_ids,
)

pytestmark = pytest.mark.django_db

ADDRESS = {
    "recipient_name": "A",
    "phone": "9999999999",
    "line1": "MG Rd",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pin_code": "560001",
}


def _counter() -> SalesChannel:
    return SalesChannel.objects.create(code="counter", name="Counter", type="pos")


def _staff() -> User:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email="channel-staff@avnnexora.in", password="x-Chan-Pass-2026", is_staff=True
    )
    user.groups.add(Group.objects.get(name=ROLE_ORDER_MANAGER))
    return user


def _cart_order(**extra) -> Order:
    variant = make_variant()
    warehouse = Warehouse.objects.create(
        name="W", code="CH-WH", city="BLR", state="Karnataka", pin_code="560001"
    )
    adjust_stock(variant_id=variant.pk, warehouse=warehouse, quantity_delta=5)
    cart = Cart.objects.create(session_key="channel-session")
    add_or_update_cart_item(cart=cart, variant_id=variant.pk, quantity=1)
    return create_order_from_cart(
        cart=cart, customer_email="c@avnnexora.in", address_data=ADDRESS, **extra
    )


def _quote_order(**extra) -> Order:
    user = User.objects.create_user(email="channel-quote@avnnexora.in", password="x-Q-Pass-2026")
    return create_order_from_quote(
        user_id=user.pk,
        customer_email=user.email,
        address_data=ADDRESS,
        quote_number="Q-1",
        item_name="Bracket",
        variant_title="PLA",
        quantity=1,
        subtotal_inr=Decimal("100.00"),
        gst_rate=Decimal("18.00"),
        tax_inr=Decimal("18.00"),
        shipping_inr=Decimal("0.00"),
        total_inr=Decimal("118.00"),
        **extra,
    )


def test_website_channel_is_seeded() -> None:
    website = SalesChannel.objects.get()
    assert (website.code, website.type, website.is_active) == ("website", "web", True)


def test_default_channel_is_created_again_if_missing() -> None:
    SalesChannel.objects.all().delete()
    assert get_default_channel() == get_default_channel()
    assert SalesChannel.objects.get().code == "website"


def test_an_order_created_without_a_channel_gets_website() -> None:
    assert make_order().channel.code == "website"


@pytest.mark.parametrize("create", [_cart_order, _quote_order])
def test_order_services_default_to_website_and_audit_it(create) -> None:
    order = create()
    assert order.channel.code == "website"
    entry = AuditLog.objects.get(model_name="orders.Order", object_id=str(order.pk))
    assert entry.new_values["channel"] == "website"


@pytest.mark.parametrize("create", [_cart_order, _quote_order])
def test_order_services_accept_another_channel(create) -> None:
    order = create(channel=_counter())
    order.refresh_from_db()
    assert order.channel.code == "counter"
    entry = AuditLog.objects.get(model_name="orders.Order", object_id=str(order.pk))
    assert entry.new_values["channel"] == "counter"


def test_database_protects_channels() -> None:
    order = make_order()
    with pytest.raises(ProtectedError):
        order.channel.delete()
    with pytest.raises(IntegrityError), transaction.atomic():
        Order.objects.filter(pk=order.pk).update(channel=None)
        if connection.vendor == "sqlite":
            connection.check_constraints()
    with pytest.raises(IntegrityError), transaction.atomic():
        SalesChannel.objects.create(code="website", name="Again", type="web")


def test_customer_and_lookup_apis_show_the_channel() -> None:
    user = User.objects.create_user(email="channel-own@avnnexora.in", password="x-Own-Pass-2026")
    order = make_order(user=user)
    client = APIClient()
    lookup = client.get(f"/api/v1/orders/{order.order_number}/", {"token": order.lookup_token})
    assert lookup.json()["channel"] == "website"
    client.force_authenticate(user)
    assert client.get("/api/v1/orders/").json()[0]["channel"] == "website"
    assert list_orders_for_user_ids([user.pk])[0]["channel"] == "website"


def test_staff_api_filters_by_channel_without_extra_queries() -> None:
    ours, theirs = make_order(), make_order(channel=_counter())
    client = APIClient()
    client.force_authenticate(_staff())
    url = "/api/v1/admin/orders/"

    def numbers(**params: str) -> set[str]:
        res = client.get(url, params)
        assert res.status_code == 200
        return {o["order_number"] for o in res.json()}

    assert numbers() == {ours.order_number, theirs.order_number}
    assert numbers(channel="website") == {ours.order_number}
    assert numbers(channel="counter") == {theirs.order_number}
    assert numbers(channel="nope") == set()

    with CaptureQueriesContext(connection) as two:
        client.get(url)
    make_order()
    with CaptureQueriesContext(connection) as three:
        client.get(url)
    assert len(three) == len(two)


def test_staff_admin_list_shows_and_filters_by_channel(client) -> None:
    ours = make_order()
    client.force_login(_staff())
    url = reverse("admin:orders_order_changelist")
    # The filter shows even while there is only one channel.
    page = client.get(url)
    assert "?channel=website" in page.content.decode()
    assert "channel" in page.context["cl"].list_display

    theirs = make_order(channel=_counter())
    assert set(client.get(url, {"channel": "website"}).context["cl"].queryset) == {ours}
    assert set(client.get(url, {"channel": "counter"}).context["cl"].queryset) == {theirs}
    assert client.get(url).context["cl"].queryset.count() == 2


def test_channels_are_view_only_in_admin(client) -> None:
    channel = get_default_channel()
    client.force_login(_staff())
    assert client.get(reverse("admin:orders_saleschannel_changelist")).status_code == 200
    assert client.get(reverse("admin:orders_saleschannel_add")).status_code == 403
    change = reverse("admin:orders_saleschannel_change", args=[channel.pk])
    assert client.post(change, {"code": "x", "name": "x", "type": "pos"}).status_code == 403
    assert client.post(
        reverse("admin:orders_saleschannel_delete", args=[channel.pk])
    ).status_code == 403
