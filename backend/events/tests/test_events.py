"""P1.4: events are saved with the change they report, and each handler runs once per event."""

from __future__ import annotations

import json
import threading
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from common.testing import make_order
from events import services
from events.handlers import HANDLERS
from events.models import DomainEvent, EventType
from events.services import emit, publish_pending_events
from events.tasks import publish_events_task
from integrations.payment import FakePaymentProvider
from manufacturing.models import PrintJob
from manufacturing.services import complete_print_job
from orders.models import Order
from orders.services import cancel_order, transition
from orders.tests.test_sales_channel import ADDRESS, _cart_order, _quote_order
from orders.tests.test_sales_channel import _staff as _order_manager
from orders.tests.test_staff_admin import _act
from payments.services import initiate_payment, issue_refund, mark_payment_captured
from quotations.models import QuoteRequest
from quotations.services import transition_quote
from returns.services import create_return_request
from returns.tests.test_returns import _setup_delivered_order
from shipping.models import Shipment
from shipping.services import create_shipment_for_order, record_tracking_event
from shipping.tests.test_shipping import _make_paid_order

pytestmark = pytest.mark.django_db


@pytest.fixture
def calls(monkeypatch) -> list[str]:
    """Replaces the handlers with one that writes down the events it was given."""
    seen: list[str] = []
    monkeypatch.setattr(services, "HANDLERS", {"spy": lambda e: seen.append(str(e.event_id))})
    return seen


def _event(**payload) -> DomainEvent:
    with transaction.atomic():
        return emit(EventType.ORDER_PAID, make_order(), payload)


def _types(obj) -> list[str]:
    found = DomainEvent.objects.filter(aggregate_type=obj._meta.label, aggregate_id=str(obj.pk))
    return list(found.order_by("id").values_list("event_type", flat=True))


# --- saving -------------------------------------------------------------------------------------


def test_a_rolled_back_change_leaves_no_event() -> None:
    order = make_order()
    with pytest.raises(RuntimeError, match="later step"), transaction.atomic():
        transition(order.pk, Order.STATUS_PAID)
        assert _types(order) == ["order.paid"]
        raise RuntimeError("later step failed")
    order.refresh_from_db()
    assert order.status == Order.STATUS_PENDING_PAYMENT
    assert _types(order) == []


def test_a_change_is_undone_if_its_event_cannot_be_saved(monkeypatch) -> None:
    order = make_order()

    def broken(*args, **kwargs):
        raise RuntimeError("no event")

    monkeypatch.setattr("orders.services.emit", broken)
    with pytest.raises(RuntimeError, match="no event"):
        transition(order.pk, Order.STATUS_PAID)
    order.refresh_from_db()
    assert order.status == Order.STATUS_PENDING_PAYMENT


@pytest.mark.django_db(transaction=True)
def test_emit_outside_a_transaction_is_refused() -> None:
    order = make_order()
    with pytest.raises(RuntimeError, match="same transaction"):
        emit(EventType.ORDER_PAID, order)
    assert _types(order) == []


@pytest.mark.parametrize(
    "payload",
    [
        {"access_token": "x"},
        {"card_last4": "x"},
        {"customer_email": "x"},
        {"lines": [{"meta": {"razorpay_signature": "x"}}]},
    ],
)
def test_secrets_card_and_personal_data_are_refused_in_payloads(payload) -> None:
    with pytest.raises(ValueError, match="Not allowed"):
        _event(**payload)


def test_events_are_append_only() -> None:
    event = _event()
    event.payload = {"changed": 1}
    with pytest.raises(PermissionError):
        event.save()
    with pytest.raises(PermissionError):
        event.delete()
    with pytest.raises(PermissionError):
        DomainEvent.objects.update(payload={})
    with pytest.raises(PermissionError):
        DomainEvent.objects.all().delete()


def test_deleting_a_user_keeps_their_events() -> None:
    user = User.objects.create_user(email="ev@avnnexora.in", password="x-Ev-Pass-2026")
    with transaction.atomic():
        event = emit(EventType.ORDER_PAID, make_order(), actor=user)
    assert event.actor == user
    User.objects.filter(pk=user.pk).delete()
    event.refresh_from_db()
    assert event.actor is None


# --- publishing ---------------------------------------------------------------------------------


def test_replaying_the_publisher_runs_a_handler_once_per_event(calls) -> None:
    events = [str(_event().event_id), str(_event().event_id)]
    assert publish_events_task() == 2
    assert publish_events_task() == 0
    assert calls == events
    event = DomainEvent.objects.latest("id")
    assert event.processed and event.processed_at and event.handled_by == ["spy"]


def test_a_failed_handler_is_retried_alone_and_does_not_block_others(calls, monkeypatch) -> None:
    broken = {"on": True}

    def flaky(event: DomainEvent) -> None:
        make_order(order_number=f"FLAKY-{event.pk}")  # undone when the handler fails
        if broken["on"] and event.pk == first.pk:
            raise ConnectionError("password=do-not-store-me")

    monkeypatch.setitem(services.HANDLERS, "flaky", flaky)
    first, second = _event(), _event()
    assert publish_pending_events() == 1  # the second one
    first.refresh_from_db()
    assert (first.processed, first.attempts, first.handled_by) == (False, 1, ["spy"])
    assert first.last_error == "flaky: ConnectionError"  # the message could hold a secret
    assert not Order.objects.filter(order_number=f"FLAKY-{first.pk}").exists()

    broken["on"] = False
    assert publish_pending_events() == 0  # not due yet
    DomainEvent.objects.filter(pk=first.pk).update(next_attempt_at=timezone.now())
    assert publish_pending_events() == 1
    assert calls == [str(first.event_id), str(second.event_id)]  # "spy" ran once for each
    assert Order.objects.filter(order_number=f"FLAKY-{first.pk}").count() == 1


def test_pauses_between_retries_grow_up_to_an_hour(monkeypatch) -> None:
    def broken(event: DomainEvent) -> None:
        raise ConnectionError

    monkeypatch.setattr(services, "HANDLERS", {"broken": broken})
    event = _event()
    pauses = []
    for _ in range(8):
        DomainEvent.objects.filter(pk=event.pk).update(next_attempt_at=timezone.now())
        before = timezone.now()
        publish_pending_events()
        event.refresh_from_db()
        pauses.append(round((event.next_attempt_at - before) / timedelta(minutes=1)))
    assert pauses == [1, 2, 4, 8, 16, 32, 60, 60]


@pytest.mark.skipif(connection.vendor != "postgresql", reason="needs row locks")
@pytest.mark.django_db(transaction=True)
def test_two_publishers_at_once_do_not_handle_an_event_twice(monkeypatch) -> None:
    started, release, seen = threading.Event(), threading.Event(), []

    def slow(event: DomainEvent) -> None:
        seen.append(event.pk)
        started.set()
        release.wait(10)

    def publish() -> None:
        try:
            publish_pending_events()
        finally:
            connection.close()

    monkeypatch.setattr(services, "HANDLERS", {"slow": slow})
    event = _event()
    first = threading.Thread(target=publish)
    first.start()
    assert started.wait(10)
    try:
        assert publish_pending_events() == 0  # skips it instead of waiting
    finally:
        release.set()
        first.join()
    assert publish_pending_events() == 0
    assert seen == [event.pk]


def test_only_the_logging_handler_is_registered(caplog) -> None:
    assert list(HANDLERS) == ["log"]
    event = _event(total_inr=Decimal("10.00"))
    with caplog.at_level("INFO", logger="events.handlers"):
        assert publish_pending_events() == 1
    assert f"order.paid orders.Order({event.aggregate_id})" in caplog.text


# --- each business change -----------------------------------------------------------------------


def _quote() -> QuoteRequest:
    user = User.objects.create_user(email="ev-quote@avnnexora.in", password="x-Ev-Pass-2026")
    return QuoteRequest.objects.create(
        customer=user,
        customer_email=user.email,
        configuration_id="11111111-1111-1111-1111-111111111111",
        model_file_id="22222222-2222-2222-2222-222222222222",
        status=QuoteRequest.STATUS_QUOTED,
        final_total_inr=Decimal("118.00"),
    )


def test_every_listed_change_emits_one_clean_event(tmp_path, settings) -> None:
    settings.MEDIA_ROOT = tmp_path
    staff = _order_manager()

    placed = _cart_order()
    assert _types(placed) == ["order.placed"]
    stock = DomainEvent.objects.filter(event_type="stock.moved").order_by("id")
    # The cart hold is a movement too, but no stock moved.
    assert [(e.payload["movement_type"], e.payload["quantity"]) for e in stock] == [
        ("adjustment_in", 5),
        ("sale", -1),
    ]
    cancel_order(placed.pk, actor=staff)
    assert _types(placed) == ["order.placed", "order.cancelled"]
    returned = DomainEvent.objects.filter(event_type="stock.moved").latest("id")
    assert returned.payload["quantity"] == 1
    assert DomainEvent.objects.get(event_type="order.cancelled").actor == staff

    assert _types(_quote_order()) == ["order.placed"]

    delivered, variant, _ = _setup_delivered_order()
    assert _types(delivered) == ["order.paid"]
    invoice = DomainEvent.objects.get(event_type="invoice.issued")
    assert invoice.payload["order_id"] == delivered.pk

    req = create_return_request(
        order_id=delivered.pk, items=[{"variant_id": variant.pk, "quantity": 1}], reason="defective"
    )
    assert _types(req) == ["return.requested"]

    for _ in range(2):  # the same request twice
        refund = issue_refund(
            order_id=delivered.pk, amount_inr=Decimal("500.00"), idempotency_key="ev-1"
        )
    assert _types(refund) == ["refund.issued"]

    shipment = create_shipment_for_order(order_id=_make_paid_order().pk, actor=staff)
    create_shipment_for_order(order_id=shipment.order_id, actor=staff)
    assert _types(shipment) == ["shipment.created"]
    assert shipment.awb_number
    for key in ("d1", "d1", "d2"):  # the same update twice, then another one
        record_tracking_event(
            awb_number=shipment.awb_number, courier_status="delivered", event_key=key
        )
    assert _types(shipment) == ["shipment.created", "shipment.delivered"]

    quote = _quote()
    transition_quote(quote, QuoteRequest.STATUS_ACCEPTED)
    assert _types(quote) == ["quote.accepted"]

    job = PrintJob.objects.create(material_code="pla", status=PrintJob.STATUS_PRINTING)
    complete_print_job(job=job, actual_grams=Decimal("12"), actual_time_hours=Decimal("2"))
    assert _types(job) == ["print_job.completed"]

    seen = set(DomainEvent.objects.values_list("event_type", flat=True))
    assert seen == set(EventType.values)  # nothing on the list was missed

    for event in DomainEvent.objects.all():
        assert services._forbidden_keys(event.payload) == []
        text = json.dumps(event.payload)
        for private in ("@", "pay_", ADDRESS["phone"], ADDRESS["line1"], "http"):
            assert private not in text, (event.event_type, private)


def test_marking_delivered_in_admin_emits_the_event(client) -> None:
    staff = _order_manager()
    shipment = create_shipment_for_order(order_id=_make_paid_order().pk)
    client.force_login(staff)
    _act(client, "orders_order", "mark_delivered_action", [shipment.order_id])
    shipment.refresh_from_db()
    assert shipment.status == Shipment.STATUS_DELIVERED
    event = DomainEvent.objects.get(event_type="shipment.delivered")
    assert event.actor == staff


def test_a_failed_refund_emits_nothing() -> None:
    class Down(FakePaymentProvider):
        def refund(self, *args, **kwargs):
            raise TimeoutError

    order = make_order("100.00")
    payment = initiate_payment(order=order)
    mark_payment_captured(
        provider_order_id=payment.provider_order_id, provider_payment_id="pay_ev_1"
    )
    with pytest.raises(ValidationError):
        issue_refund(
            order_id=order.pk,
            amount_inr=Decimal("10.00"),
            idempotency_key="ev-down",
            provider=Down(),
        )
    assert not DomainEvent.objects.filter(event_type="refund.issued").exists()


def test_admin_is_view_only(admin_client) -> None:
    event = _event()
    assert admin_client.get(reverse("admin:events_domainevent_changelist")).status_code == 200
    url = reverse("admin:events_domainevent_change", args=[event.pk])
    assert admin_client.get(url).status_code == 200
    assert admin_client.post(url, {"processed": "on"}).status_code == 403
    assert admin_client.get(reverse("admin:events_domainevent_add")).status_code == 403
    delete = reverse("admin:events_domainevent_delete", args=[event.pk])
    assert admin_client.post(delete, {"post": "yes"}).status_code == 403
