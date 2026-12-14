"""What Shiprocket receives, and what we do with its answers (launch gate L-56).

A stand-in replaces the network. It refuses requests that miss a field marked REQUIRED in
Shiprocket's reference (https://apidocs.shiprocket.in, read 2026-12-15) and gives the documented
answers. It is not Shiprocket: a live shipment is still needed (L-03).
"""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.parse
from decimal import Decimal
from email.message import Message
from typing import Any

import pytest
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.utils import timezone

from common.checks import check_courier
from common.testing import make_variant
from integrations.shipping import (
    DelhiveryShippingProvider,
    FakeShippingProvider,
    ShiprocketShippingProvider,
    get_shipping_provider,
)
from orders.models import Order, OrderAddress, OrderLine
from orders.services import transition
from returns.models import ReturnRequest
from returns.services import approve_return_request
from shipping.models import Shipment, TrackingEvent
from shipping.services import create_shipment_for_order, poll_active_shipments

pytestmark = pytest.mark.django_db

COMMON = "order_id order_date order_items payment_method sub_total length breadth height weight"
ADHOC = (
    f"{COMMON} pickup_location billing_customer_name billing_address billing_city billing_pincode "
    "billing_state billing_country billing_email billing_phone shipping_is_billing"
).split()
RETURN = (
    f"{COMMON} pickup_customer_name pickup_address pickup_city pickup_state pickup_country "
    "pickup_pincode pickup_email pickup_phone shipping_customer_name shipping_address "
    "shipping_city shipping_country shipping_pincode shipping_state shipping_phone"
).split()
PICKUP = {
    "pickup_location": "Main Workshop",
    "name": "AVN Dispatch",
    "address": "12 Peenya Industrial Area",
    "address_2": "Phase 2",
    "city": "Bengaluru",
    "state": "Karnataka",
    "country": "India",
    "pin_code": "560058",
    "email": "dispatch@demo.avnnexora.invalid",
    "phone": "9000000001",
}


class StandIn:
    """Answers the calls the way the reference documents them."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, Any]] = []
        self.orders: dict[str, dict[str, Any]] = {}
        self.fail: dict[str, tuple[int, dict[str, Any]] | Exception] = {}
        self.lose_reply: set[str] = set()

    def sent(self, path: str) -> list[Any]:
        return [body for _, called, body in self.calls if called == path]

    def __call__(self, req: Any, timeout: int = 0) -> Any:
        url = urllib.parse.urlsplit(req.full_url)
        path = url.path.removeprefix("/v1/external")
        query = dict(urllib.parse.parse_qsl(url.query))
        body = json.loads(req.data) if req.data else query
        self.calls.append((req.get_method(), path, body))
        planned = self.fail.get(path)
        if isinstance(planned, Exception):
            raise planned
        status, answer = planned or self.answer(path, body)
        if path in self.lose_reply:
            self.lose_reply.discard(path)
            raise TimeoutError("timed out")
        data = json.dumps(answer).encode()
        if status >= 400:
            raise urllib.error.HTTPError(req.full_url, status, "error", Message(), io.BytesIO(data))
        return io.BytesIO(data)

    def answer(self, path: str, body: Any) -> tuple[int, dict[str, Any]]:
        if path == "/auth/login":
            return 200, {"token": "t"}
        if path == "/settings/company/pickup":
            return 200, {"data": {"shipping_address": [PICKUP]}}
        if path in ("/orders", "/orders/processing/return"):
            return 200, {"data": [o for o in self.orders.values() if o["list"] == path]}
        if path in ("/orders/create/adhoc", "/orders/create/return"):
            return self.create(path, body)
        if path.startswith("/shipments/"):
            return 200, {"data": self.shipment(path.rsplit("/", 1)[1])}
        if path == "/courier/assign/awb":
            shipment = self.shipment(body["shipment_id"])
            if shipment["awb"]:
                return 400, {"message": "Oops! Cannot reassign courier for this shipment."}
            shipment["awb"] = f"32105570{shipment['id']}"
            shipment["courier"] = "Amazon Surface"
            data = {"awb_code": shipment["awb"], "courier_name": shipment["courier"]}
            return 200, {"awb_assign_status": 1, "response": {"data": data}}
        if path == "/courier/generate/pickup":
            assert isinstance(body["shipment_id"], list)
            return 200, {"pickup_status": 1, "response": {"status": 3}}
        if path == "/courier/generate/label":
            assert isinstance(body["shipment_id"], list)
            return 200, {"label_created": 1, "label_url": "https://labels.example/1.pdf"}
        if path == "/courier/serviceability/":
            found = [{"estimated_delivery_days": "4"}]
            return 200, {"data": {"available_courier_companies": found}}
        raise AssertionError(f"unexpected call {path}")

    def create(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        required = RETURN if path.endswith("return") else ADHOC
        missing = [name for name in required if body.get(name) in (None, "", [])]
        for item in body.get("order_items") or []:
            missing += [n for n in ("name", "sku", "units", "selling_price") if n not in item]
        if body.get("order_id") in self.orders:
            missing.append("order_id (has already been taken)")
        if missing:
            return 422, {"message": "Oops! Invalid Data.", "errors": {m: [m] for m in missing}}
        number = 100 + len(self.orders)
        self.orders[body["order_id"]] = {
            "id": number + 1000,
            "channel_order_id": body["order_id"],
            "status": "NEW",
            "list": "/orders/processing/return" if path.endswith("return") else "/orders",
            "shipments": [{"id": number, "awb": None, "courier": None}],
        }
        # The order reply never carries a tracking number: "awb_code": null.
        return 200, {"order_id": number + 1000, "shipment_id": number, "awb_code": None}

    def shipment(self, number: Any) -> dict[str, Any]:
        rows = [s for o in self.orders.values() for s in o["shipments"]]
        return next(s for s in rows if s["id"] == int(number))


@pytest.fixture
def shiprocket(monkeypatch):
    cache.clear()
    monkeypatch.setenv("DELIVERY_PROVIDER", "shiprocket")
    monkeypatch.setenv("SHIPROCKET_EMAIL", "api@demo.avnnexora.invalid")
    monkeypatch.setenv("SHIPROCKET_PASSWORD", "stand-in")
    monkeypatch.setenv("SHIPROCKET_PICKUP_LOCATION", "Main Workshop")
    stand_in = StandIn()
    monkeypatch.setattr("urllib.request.urlopen", stand_in)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    yield stand_in
    cache.clear()


def _paid_order(
    *, address: bool = True, phone: str = "+91 98765 43210", weight_grams: int | None = None
) -> Order:
    variant = make_variant("1000.00")
    variant.product.weight_grams = weight_grams
    variant.product.save()
    order = Order.objects.create(
        customer_email="buyer@demo.avnnexora.invalid",
        subtotal_inr=Decimal("2000.00"),
        discount_inr=Decimal("100.00"),
        tax_inr=Decimal("342.00"),
        shipping_inr=Decimal("99.00"),
        total_inr=Decimal("2341.00"),
    )
    if address:
        OrderAddress.objects.create(
            order=order,
            recipient_name="Asha Rao",
            phone=phone,
            line1="4 MG Road",
            line2="Near Metro",
            city="Mysuru",
            state="Karnataka",
            pin_code="570001",
        )
    OrderLine.objects.create(
        order=order,
        variant=variant,
        sku="PLA-1",
        name="PLA Filament",
        variant_title="Black",
        quantity=2,
        unit_price_inr=Decimal("1000.00"),
        gst_rate=Decimal("18.00"),
        hsn_code="3916",
        line_total_inr=Decimal("2000.00"),
    )
    return transition(order.pk, Order.STATUS_PAID, reason="Paid")


def _return_for(order: Order) -> ReturnRequest:
    for step in (Order.STATUS_PROCESSING, Order.STATUS_SHIPPED, Order.STATUS_DELIVERED):
        transition(order.pk, step)
    return ReturnRequest.objects.create(
        order=order,
        customer_email=order.customer_email,
        items_json=[{"variant_id": order.lines.get().variant_id, "quantity": 1}],
        reason="defective",
    )


# --- Outgoing shipment ---------------------------------------------------------------------------


def test_shipment_request_carries_address_items_and_pickup_location(shiprocket):
    order = _paid_order()
    shipment = create_shipment_for_order(
        order_id=order.pk, weight_grams=1500, dimensions_cm="30x20x10"
    )

    (body,) = shiprocket.sent("/orders/create/adhoc")
    assert body["order_id"] == order.order_number
    assert body["order_date"] == timezone.localtime(order.created_at).strftime("%Y-%m-%d %H:%M")
    assert body["pickup_location"] == "Main Workshop"
    assert body["billing_customer_name"] == "Asha Rao"
    assert (body["billing_address"], body["billing_address_2"]) == ("4 MG Road", "Near Metro")
    assert (body["billing_city"], body["billing_state"]) == ("Mysuru", "Karnataka")
    assert (body["billing_pincode"], body["billing_phone"]) == (570001, 9876543210)
    assert (body["billing_country"], body["shipping_is_billing"]) == ("India", True)
    assert body["billing_email"] == "buyer@demo.avnnexora.invalid"
    # Selling price includes GST; the sub total is what the customer paid.
    (item,) = body["order_items"]
    assert (item["sku"], item["units"], item["selling_price"]) == ("PLA-1", 2, 1180.0)
    assert (body["payment_method"], body["sub_total"]) == ("Prepaid", 2341.0)
    assert (body["length"], body["breadth"], body["height"], body["weight"]) == (30, 20, 10, 1.5)

    order.refresh_from_db()
    assert order.status == Order.STATUS_SHIPPED
    assert (shipment.awb_number, shipment.courier) == ("32105570100", "Amazon Surface")
    assert shipment.label_url == "https://labels.example/1.pdf"
    assert shiprocket.sent("/courier/generate/pickup") == [{"shipment_id": [100]}]


def test_no_tracking_number_means_not_shipped(shiprocket):
    shiprocket.fail["/courier/assign/awb"] = (
        200,
        {
            "awb_assign_status": 0,
            "response": {"data": {"awb_assign_error": "Awb Assignment Failed"}},
        },
    )
    order = _paid_order()
    with pytest.raises(ValidationError, match="Awb Assignment Failed"):
        create_shipment_for_order(order_id=order.pk)
    order.refresh_from_db()
    shipment = Shipment.objects.get(order=order)
    assert order.status == Order.STATUS_PAID
    assert (shipment.status, shipment.awb_number) == (Shipment.STATUS_FAILED, None)
    assert "Awb Assignment Failed" in shipment.last_error

    # The retry goes on with the order Shiprocket already has.
    shiprocket.fail.clear()
    assert create_shipment_for_order(order_id=order.pk).awb_number == "32105570100"
    assert len(shiprocket.sent("/orders/create/adhoc")) == 1


@pytest.mark.parametrize("lost", ["/orders/create/adhoc", "/courier/assign/awb"])
def test_lost_reply_is_recovered_without_a_second_parcel(shiprocket, lost):
    shiprocket.lose_reply.add(lost)
    order = _paid_order()
    with pytest.raises(ValidationError):
        create_shipment_for_order(order_id=order.pk)
    assert create_shipment_for_order(order_id=order.pk).awb_number == "32105570100"
    assert len(shiprocket.sent(lost)) == 1
    assert len(shiprocket.orders) == 1


def test_order_cancelled_in_shiprocket_is_not_reused(shiprocket):
    order = _paid_order()
    shiprocket.fail["/courier/assign/awb"] = (400, {"message": "Low balance"})
    with pytest.raises(ValidationError, match="Low balance"):
        create_shipment_for_order(order_id=order.pk)
    shiprocket.orders[order.order_number]["status"] = "CANCELED"
    with pytest.raises(ValidationError, match="cancelled in Shiprocket"):
        create_shipment_for_order(order_id=order.pk)


def test_refused_request_shows_shiprockets_reason(shiprocket):
    shiprocket.fail["/orders/create/adhoc"] = (
        422,
        {"message": "Oops! Invalid Data.", "errors": {"billing_phone": ["Phone is invalid."]}},
    )
    with pytest.raises(ValidationError, match="Phone is invalid"):
        create_shipment_for_order(order_id=_paid_order().pk)


def test_parcel_without_pickup_booking_keeps_its_number_and_warns(shiprocket):
    shiprocket.fail["/courier/generate/pickup"] = (400, {"message": "Invalid shipment id"})
    shiprocket.fail["/courier/generate/label"] = (200, {"label_created": 0})
    shipment = create_shipment_for_order(order_id=_paid_order().pk)
    assert (shipment.status, shipment.label_url) == (Shipment.STATUS_CREATED, "")
    assert shipment.awb_number == "32105570100"
    assert "pickup" in shipment.last_error.lower()


def test_incomplete_order_is_stopped_before_shiprocket(shiprocket):
    with pytest.raises(ValidationError, match="delivery address"):
        create_shipment_for_order(order_id=_paid_order(address=False).pk)
    with pytest.raises(ValidationError, match="phone"):
        create_shipment_for_order(order_id=_paid_order(phone="12345").pk)
    with pytest.raises(ValidationError, match="Box size"):
        create_shipment_for_order(order_id=_paid_order().pk, dimensions_cm="large")
    assert shiprocket.orders == {}


def test_unknown_pickup_location_names_the_setting(shiprocket, monkeypatch):
    monkeypatch.setenv("SHIPROCKET_PICKUP_LOCATION", "Old Office")
    with pytest.raises(ValidationError, match="SHIPROCKET_PICKUP_LOCATION"):
        create_shipment_for_order(order_id=_paid_order().pk)
    assert shiprocket.orders == {}


def test_weight_comes_from_the_catalogue_when_staff_give_none(shiprocket):
    create_shipment_for_order(order_id=_paid_order(weight_grams=1100).pk)
    create_shipment_for_order(order_id=_paid_order().pk)  # no catalogue weight: 1 kg, as before
    assert [b["weight"] for b in shiprocket.sent("/orders/create/adhoc")] == [2.2, 1.0]


def test_retry_uses_the_corrected_weight(shiprocket):
    order = _paid_order()
    shiprocket.fail["/orders/create/adhoc"] = (422, {"message": "Too heavy"})
    with pytest.raises(ValidationError, match="Too heavy"):
        create_shipment_for_order(order_id=order.pk, weight_grams=90000)
    shiprocket.fail.clear()
    assert create_shipment_for_order(order_id=order.pk, weight_grams=900).weight_grams == 900
    assert shiprocket.sent("/orders/create/adhoc")[-1]["weight"] == 0.9


# --- Returns -------------------------------------------------------------------------------------


def test_return_is_collected_from_the_customer_and_sent_to_us(shiprocket):
    order = _paid_order()
    req = approve_return_request(return_id=_return_for(order).pk)

    (body,) = shiprocket.sent("/orders/create/return")
    assert body["order_id"] == f"R{req.pk}-{order.order_number}"
    assert (body["pickup_customer_name"], body["pickup_address"]) == ("Asha Rao", "4 MG Road")
    assert (body["pickup_pincode"], body["pickup_phone"]) == (570001, "9876543210")
    assert (body["shipping_customer_name"], body["shipping_pincode"]) == ("AVN Dispatch", 560058)
    assert body["shipping_address"] == "12 Peenya Industrial Area"
    assert body["shipping_phone"] == 9000000001
    (item,) = body["order_items"]
    assert (item["sku"], item["units"], item["selling_price"]) == ("PLA-1", 1, 1180.0)
    assert (body["payment_method"], body["sub_total"]) == ("Prepaid", 1180.0)
    assert shiprocket.sent("/courier/assign/awb") == [{"shipment_id": 100, "is_return": 1}]
    assert req.return_awb == "32105570100"


def test_return_without_a_tracking_number_stays_requested(shiprocket):
    shiprocket.fail["/courier/assign/awb"] = (400, {"message": "No courier available"})
    order = _paid_order()
    ret = _return_for(order)
    with pytest.raises(ValidationError, match="No courier available"):
        approve_return_request(return_id=ret.pk)
    ret.refresh_from_db()
    order.refresh_from_db()
    assert (ret.status, ret.return_awb) == (ReturnRequest.STATUS_REQUESTED, "")
    assert order.status == Order.STATUS_DELIVERED

    shiprocket.fail.clear()
    assert approve_return_request(return_id=ret.pk).return_awb == "32105570100"
    assert len(shiprocket.sent("/orders/create/return")) == 1


# --- PIN codes and tracking ----------------------------------------------------------------------


def test_pin_check_starts_from_the_pickup_location(shiprocket):
    assert get_shipping_provider().check_serviceability("570001").estimated_days == 4
    (query,) = shiprocket.sent("/courier/serviceability/")
    assert (query["pickup_postcode"], query["delivery_postcode"]) == ("560058", "570001")


def _activity(label: str, place: str) -> dict[str, str]:
    return {"sr-status-label": label, "location": place}


def test_repeated_polls_do_not_repeat_events_and_one_failure_does_not_stop_the_rest(shiprocket):
    bad = create_shipment_for_order(order_id=_paid_order().pk)
    good = create_shipment_for_order(order_id=_paid_order().pk)
    none_yet = {"tracking_data": {"track_status": 0, "error": "There is no activities found"}}
    shiprocket.fail[f"/courier/track/awb/{bad.awb_number}"] = (404, {"message": "404 Not Found"})
    track = f"/courier/track/awb/{good.awb_number}"
    shiprocket.fail[track] = (200, none_yet)
    assert poll_active_shipments() == 0

    # Newest first, as Shiprocket lists them.
    activities = [_activity("PICKED UP", "Bengaluru")]
    shiprocket.fail[track] = (200, {"tracking_data": {"shipment_track_activities": activities}})
    assert poll_active_shipments() == 1
    activities.insert(0, _activity("IN TRANSIT", "Mandya"))
    assert poll_active_shipments() == 1
    assert list(
        TrackingEvent.objects.filter(shipment=good).values_list("courier_status", flat=True)
    ) == ["picked_up", "in_transit"]


def test_poll_fails_when_no_shipment_could_be_read(shiprocket):
    shipment = create_shipment_for_order(order_id=_paid_order().pk)
    shiprocket.fail[f"/courier/track/awb/{shipment.awb_number}"] = TimeoutError("down")
    with pytest.raises(OSError):
        poll_active_shipments()


# --- No invented numbers, no silent fake courier -------------------------------------------------


@pytest.mark.parametrize("answer", [TimeoutError("down"), (200, {"success": True})])
def test_delhivery_never_invents_a_number(shiprocket, monkeypatch, answer):
    monkeypatch.setattr(StandIn, "answer", lambda self, path, body: (200, {"success": True}))
    if isinstance(answer, Exception):
        monkeypatch.setattr("urllib.request.urlopen", _raise(answer))
    provider = DelhiveryShippingProvider(api_key="stand-in")
    with pytest.raises(OSError):
        provider.create_shipment("AVN-1", {})
    with pytest.raises(OSError):
        provider.create_return("AVN-1", {})


def _raise(error: Exception) -> Any:
    def call(*args: Any, **kwargs: Any) -> Any:
        raise error

    return call


@pytest.fixture
def live(settings, monkeypatch):
    """Production: a real courier is required."""
    settings.REQUIRE_COURIER = True
    settings.ALLOW_FAKE_COURIER = False
    for name in (
        "DELIVERY_PROVIDER",
        "DELHIVERY_API_KEY",
        "SHIPROCKET_EMAIL",
        "SHIPROCKET_PASSWORD",
        "SHIPROCKET_PICKUP_LOCATION",
    ):
        monkeypatch.delenv(name, raising=False)
    return settings


@pytest.mark.parametrize("choice", ["", "fake", "shiprocket", "delhivery", "typo"])
def test_production_never_ships_with_the_fake_courier(live, monkeypatch, choice):
    monkeypatch.setenv("DELIVERY_PROVIDER", choice)
    assert not isinstance(get_shipping_provider(), FakeShippingProvider)
    order = _paid_order()
    with pytest.raises(ValidationError, match="courier"):
        create_shipment_for_order(order_id=order.pk)
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    # Checkout treats it like a courier outage: the flat shipping charge applies.
    with pytest.raises(OSError):
        get_shipping_provider().check_serviceability("560001")
    assert [e.id for e in check_courier(None)] == ["avn.E003"]


def test_staging_may_use_the_fake_courier_on_purpose(live):
    live.ALLOW_FAKE_COURIER = True
    assert isinstance(get_shipping_provider(), FakeShippingProvider)
    assert [e.id for e in check_courier(None)] == ["avn.W003"]


def test_production_check_needs_login_and_pickup_location(live, monkeypatch):
    monkeypatch.setenv("SHIPROCKET_EMAIL", "api@demo.avnnexora.invalid")
    monkeypatch.setenv("SHIPROCKET_PASSWORD", "stand-in")
    (error,) = check_courier(None)
    assert error.id == "avn.E003"
    assert "SHIPROCKET_PICKUP_LOCATION" in error.msg
    monkeypatch.setenv("SHIPROCKET_PICKUP_LOCATION", "Main Workshop")
    assert check_courier(None) == []
    assert isinstance(get_shipping_provider(), ShiprocketShippingProvider)


def test_delhivery_in_production_is_a_warning(live, monkeypatch):
    monkeypatch.setenv("DELIVERY_PROVIDER", "delhivery")
    monkeypatch.setenv("DELHIVERY_API_KEY", "stand-in")
    assert [e.id for e in check_courier(None)] == ["avn.W004"]


def test_development_is_unchanged(settings, monkeypatch):
    settings.REQUIRE_COURIER = False
    monkeypatch.setenv("DELIVERY_PROVIDER", "shiprocket")
    monkeypatch.delenv("SHIPROCKET_EMAIL", raising=False)
    assert isinstance(get_shipping_provider(), FakeShippingProvider)
    assert check_courier(None) == []
