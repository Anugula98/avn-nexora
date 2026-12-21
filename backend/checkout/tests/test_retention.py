"""Old guest carts, checkout sessions and handled webhooks are deleted (PROD-095)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from cart.models import Cart, CartItem
from checkout.models import CheckoutSession
from checkout.tasks import purge_old_shopping_data_task
from common.testing import give_stock, make_variant
from inventory.models import InventoryReservation
from inventory.services import reserve_stock
from payments.models import PaymentEvent
from payments.tasks import purge_processed_payment_events_task

pytestmark = pytest.mark.django_db
OLD = timezone.now() - timedelta(days=31)


def _cart(age_days: int = 31, *, user_id: int | None = None, item_age_days: int | None = None):
    cart = Cart.objects.create(user_id=user_id, session_key=None if user_id else uuid.uuid4().hex)
    variant = make_variant()
    CartItem.objects.create(cart=cart, variant_id=variant.pk, unit_price_snapshot=Decimal("1"))
    when = timezone.now() - timedelta(days=age_days)
    Cart.objects.filter(pk=cart.pk).update(updated_at=when)
    item_when = timezone.now() - timedelta(days=item_age_days if item_age_days else age_days)
    CartItem.objects.filter(cart=cart).update(updated_at=item_when)
    return cart


def _session(cart_id: int, age_days: int):
    session = CheckoutSession.objects.create(
        cart_id=cart_id, customer_email="guest@demo.invalid", pin_code="560001"
    )
    when = timezone.now() - timedelta(days=age_days)
    CheckoutSession.objects.filter(pk=session.pk).update(updated_at=when)
    return session


def test_old_guest_carts_and_sessions_go_and_the_rest_stay():
    old = _cart(31)
    fresh = _cart(5)
    item_touched = _cart(31, item_age_days=2)
    account = _cart(400, user_id=77)
    old_session, new_session = _session(old.pk, 31), _session(fresh.pk, 1)

    assert purge_old_shopping_data_task() == {"checkout_sessions": 1, "guest_carts": 1}

    assert set(Cart.objects.values_list("pk", flat=True)) == {fresh.pk, item_touched.pk, account.pk}
    assert not CartItem.objects.filter(cart_id=old.pk).exists()
    assert set(CheckoutSession.objects.values_list("pk", flat=True)) == {new_session.pk}
    assert not CheckoutSession.objects.filter(pk=old_session.pk).exists()


def test_a_deleted_cart_gives_its_held_stock_back():
    cart = _cart(31)
    level = give_stock(make_variant().pk, 3)
    reserve_stock(variant_id=level.variant_id, quantity=2, owner_key=cart.owner_key())
    Cart.objects.filter(pk=cart.pk).update(updated_at=OLD)
    purge_old_shopping_data_task()
    held = InventoryReservation.objects.filter(owner_key=cart.owner_key())
    assert not held.filter(status=InventoryReservation.STATUS_ACTIVE).exists()


def test_only_old_handled_payment_events_go():
    def event(key: str, processed: bool, age_days: int) -> PaymentEvent:
        row = PaymentEvent.objects.create(
            idempotency_key=key, event_type="payment.captured", processed=processed
        )
        when = timezone.now() - timedelta(days=age_days)
        PaymentEvent.objects.filter(pk=row.pk).update(created_at=when)
        return row

    event("old-done", True, 91)
    keep = {event("new-done", True, 10).pk, event("old-waiting", False, 200).pk}
    assert purge_processed_payment_events_task() == 1
    assert set(PaymentEvent.objects.values_list("pk", flat=True)) == keep
