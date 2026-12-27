"""Above a limit, a stock change needs someone other than its asker to approve it (PROD-104)."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse

from common.testing import give_stock, make_variant
from inventory.models import InventoryAdjustment
from inventory.wms_services import approve_adjustment, record_stock_recount

pytestmark = pytest.mark.django_db


@pytest.fixture
def people():
    make = get_user_model().objects.create_superuser
    return make(email="asker@demo.invalid", password=None), make(
        email="checker@demo.invalid", password=None
    )


def _ask(level, quantity, asker):
    return InventoryAdjustment.objects.create(
        variant_id=level.variant_id,
        warehouse=level.warehouse,
        quantity=quantity,
        reason="count",
        requested_by=asker,
    )


def test_the_asker_approves_small_changes_but_not_large_ones(people, settings):
    settings.STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT = 10
    asker, checker = people
    level = give_stock(make_variant().pk, 50)

    assert approve_adjustment(_ask(level, 10, asker), actor=asker).status == "approved"
    large = _ask(level, -11, asker)
    with pytest.raises(ValidationError, match="second person"):
        approve_adjustment(large, actor=asker)
    large.refresh_from_db()
    assert large.status == InventoryAdjustment.STATUS_PENDING
    assert approve_adjustment(large, actor=checker).approved_by == checker
    level.refresh_from_db()
    assert level.quantity_on_hand == 49

    unknown = _ask(level, 20, None)
    with pytest.raises(ValidationError, match="second person"):
        approve_adjustment(unknown, actor=checker)


def test_a_stock_count_is_not_held_back(people, settings):
    settings.STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT = 10
    asker, _ = people
    level = give_stock(make_variant().pk, 5)
    record_stock_recount(
        variant_id=level.variant_id,
        warehouse=level.warehouse,
        counted=40,
        actor=asker,
        count_ref="YEAR-END",
    )
    level.refresh_from_db()
    assert level.quantity_on_hand == 40


STOCK_URL = "/api/v1/admin/inventory/stock/"


def _quick_adjust(client, level, delta):
    return client.post(
        reverse("admin:catalog_productvariant_changelist"),
        {
            "action": "quick_stock_adjust_action",
            "_selected_action": [level.variant_id],
            "apply": "1",
            "warehouse_id": level.warehouse_id,
            "quantity_delta": delta,
            "reason": "New delivery",
        },
        follow=True,
    )


@pytest.mark.parametrize("delta", [100, -11])
@pytest.mark.parametrize("screen", ["stock page", "quick adjust"])
def test_a_large_change_from_a_staff_screen_waits_for_a_second_person(
    people, settings, client, screen, delta
):
    settings.STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT = 10
    asker, checker = people
    level = give_stock(make_variant().pk, 50)
    client.force_login(asker)
    if screen == "stock page":
        body = {
            "variant_id": level.variant_id,
            "warehouse_id": level.warehouse_id,
            "quantity_delta": delta,
        }
        response = client.post(STOCK_URL, body, content_type="application/json")
        assert (response.status_code, response.json()["status"]) == (202, "pending")
    else:
        response = _quick_adjust(client, level, delta)
        assert "waits for a second person" in response.content.decode()

    level.refresh_from_db()
    assert level.quantity_on_hand == 50
    waiting = InventoryAdjustment.objects.get(status="pending")
    assert (waiting.quantity, waiting.requested_by) == (delta, asker)
    with pytest.raises(ValidationError, match="second person"):
        approve_adjustment(waiting, actor=asker)
    approve_adjustment(waiting, actor=checker)
    level.refresh_from_db()
    assert level.quantity_on_hand == 50 + delta


@pytest.mark.parametrize("delta", [10, -10])
def test_a_small_change_from_a_staff_screen_applies_at_once(people, settings, client, delta):
    settings.STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT = 10
    level = give_stock(make_variant().pk, 50)
    client.force_login(people[0])
    body = {
        "variant_id": level.variant_id,
        "warehouse_id": level.warehouse_id,
        "quantity_delta": delta,
    }
    assert client.post(STOCK_URL, body, content_type="application/json").status_code == 200
    assert "Adjusted stock for 1 variant" in _quick_adjust(client, level, delta).content.decode()
    level.refresh_from_db()
    assert level.quantity_on_hand == 50 + 2 * delta
    assert not InventoryAdjustment.objects.exists()


def test_the_admin_home_shows_stock_changes_that_wait(people, client):
    level = give_stock(make_variant().pk, 5)
    _ask(level, 30, people[0])
    client.force_login(people[1])
    assert "Stock changes to approve" in client.get("/admin/").content.decode()
