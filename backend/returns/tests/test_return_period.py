"""The return period counts from the delivery, not from the order's last change (PROD-100)."""

from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from orders.models import Order, OrderStatusHistory
from orders.services import transition
from returns.models import ReturnRequest
from returns.services import create_return_request
from returns.tests.test_returns import _setup_delivered_order
from shipping.models import Shipment
from shipping.services import create_shipment_for_order, record_tracking_event

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _media(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path


def _ask(order: Order, variant) -> ReturnRequest:
    return create_return_request(
        order_id=order.pk, items=[{"variant_id": variant.pk, "quantity": 1}], reason="Damaged"
    )


def _forget_status_history(order: Order) -> None:
    """Orders that the shared helper makes are delivered today; the tests set their own day."""
    OrderStatusHistory.objects.filter(order=order).delete()


def _delivered_by_staff(order: Order, *, days_ago: int) -> None:
    row = OrderStatusHistory.objects.create(
        order=order, from_status=Order.STATUS_SHIPPED, to_status=Order.STATUS_DELIVERED
    )
    OrderStatusHistory.objects.filter(pk=row.pk).update(
        created_at=timezone.now() - timedelta(days=days_ago)
    )


def test_a_change_today_does_not_reopen_the_period():
    order, variant, _ = _setup_delivered_order()
    _forget_status_history(order)
    _delivered_by_staff(order, days_ago=8)
    order.refresh_from_db()
    order.save()  # changed today
    with pytest.raises(ValidationError, match="expired"):
        _ask(order, variant)
    assert not ReturnRequest.objects.exists()


def test_an_old_order_delivered_recently_can_be_returned():
    order, variant, _ = _setup_delivered_order()
    _forget_status_history(order)
    _delivered_by_staff(order, days_ago=6)
    Order.objects.filter(pk=order.pk).update(updated_at=timezone.now() - timedelta(days=30))
    assert _ask(order, variant).status == ReturnRequest.STATUS_REQUESTED


def test_a_rejected_return_does_not_start_the_period_again():
    order, variant, _ = _setup_delivered_order()
    _forget_status_history(order)
    _delivered_by_staff(order, days_ago=8)
    transition(order.pk, Order.STATUS_RETURN_REQUESTED)
    transition(order.pk, Order.STATUS_DELIVERED, reason="Return rejected")
    with pytest.raises(ValidationError, match="expired"):
        _ask(order, variant)


@pytest.mark.parametrize(("days_ago", "allowed"), [(8, False), (6, True)])
def test_the_couriers_delivery_time_comes_first(days_ago, allowed):
    """The courier is asked late: the order became delivered today, the parcel arrived earlier."""
    order, variant, _ = _setup_delivered_order()
    _forget_status_history(order)
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_PAID)
    shipment: Shipment = create_shipment_for_order(order_id=order.pk)
    record_tracking_event(
        awb_number=str(shipment.awb_number),
        courier_status="Delivered",
        event_key="d1",
        occurred_at=timezone.now() - timedelta(days=days_ago),
    )
    order.refresh_from_db()
    assert order.status == Order.STATUS_DELIVERED
    if allowed:
        assert _ask(order, variant).status == ReturnRequest.STATUS_REQUESTED
    else:
        with pytest.raises(ValidationError, match="expired"):
            _ask(order, variant)
