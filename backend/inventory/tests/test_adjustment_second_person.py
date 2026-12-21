"""Above a limit, a stock change needs someone other than its asker to approve it (PROD-104)."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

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
