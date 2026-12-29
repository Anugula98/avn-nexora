"""What Delhivery receives, its answers, and the admin flags that choose the courier.

The stand-in follows Delhivery's reference (https://delhivery-express-api-doc.readme.io, read
2026-12-15). It is not Delhivery: their test system and a live shipment are still needed (L-03).
"""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.parse
from datetime import datetime
from decimal import Decimal
from email.message import Message
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.contrib import admin
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse

from accounts.models import User
from common.checks import check_courier
from common.flags import is_enabled, set_flag
from common.models import FeatureFlag
from integrations.shipping import (
    DelhiveryShippingProvider,
    FakeShippingProvider,
    ShiprocketShippingProvider,
    UnavailableShippingProvider,
    get_shipping_provider,
)
from orders.models import Order
from returns.models import ReturnRequest
from returns.services import approve_return_request
from shipping.models import Shipment, TrackingEvent
from shipping.services import (
    create_shipment_for_order,
    estimate_delivery_for_pin,
    poll_active_shipments,
)
from shipping.tests.test_shiprocket import StandIn as ShiprocketStandIn
from shipping.tests.test_shiprocket import _paid_order, _return_for

pytestmark = pytest.mark.django_db

INDIA = ZoneInfo("Asia/Kolkata")
LIVE = "track.delhivery.com"


class StandIn:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, Any]] = []
        self.hosts: set[str] = set()
        self.orders: dict[str, dict[str, Any]] = {}
        self.pins = {"570001": {"pre_paid": "Y", "pickup": "Y"}}
        self.fail: dict[str, tuple[int, Any] | Exception] = {}
        self.lose_reply = False

    def sent(self, path: str) -> list[Any]:
        return [body for _, called, body in self.calls if called == path]

    def __call__(self, req: Any, timeout: int = 0) -> Any:
        url = urllib.parse.urlsplit(req.full_url)
        self.hosts.add(url.netloc)
        assert req.get_header("Authorization") == "Token stand-in"
        assert "stand-in" not in req.full_url
        body: Any = dict(urllib.parse.parse_qsl(url.query))
        if url.path == "/api/cmu/create.json":
            form = dict(urllib.parse.parse_qsl(req.data.decode()))
            assert form["format"] == "json"  # "format key missing in the post" otherwise
            body = json.loads(form["data"])
        elif req.data:
            body = json.loads(req.data)
        self.calls.append((req.get_method(), url.path, body))
        planned = self.fail.get(url.path)
        if isinstance(planned, Exception):
            raise planned
        status, answer = planned or self.answer(url.path, body)
        if url.path == "/api/cmu/create.json" and self.lose_reply:
            self.lose_reply = False
            raise TimeoutError("timed out")
        data = json.dumps(answer).encode()
        if status >= 400:
            raise urllib.error.HTTPError(req.full_url, status, "error", Message(), io.BytesIO(data))
        return io.BytesIO(data)

    def answer(self, path: str, body: Any) -> tuple[int, Any]:
        if path == "/c/api/pin-codes/json/":
            found = self.pins.get(body["filter_codes"])
            return 200, {"delivery_codes": [{"postal_code": found}] if found else []}
        if path == "/api/v1/packages/json/":
            wanted = body.get("ref_ids") or body["waybill"]
            rows = [o for o in self.orders.values() if wanted in (o["ReferenceNo"], o["AWB"])]
            if not rows:
                return 200, {"Error": "No such waybill or Order Id found"}
            return 200, {"ShipmentData": [{"Shipment": o} for o in rows]}
        if path == "/api/cmu/create.json":
            return self.create(body)
        if path == "/fm/request/new/":
            assert set(body) >= {"pickup_time", "pickup_date", "pickup_location"}
            return 201, {"pickup_id": 1}
        raise AssertionError(f"unexpected call {path}")

    def create(self, body: dict[str, Any]) -> tuple[int, Any]:
        (parcel,) = body["shipments"]
        failed = {"success": False, "error": True}
        if body["pickup_location"]["name"] != "AVN Peenya":
            return 200, {**failed, "rmk": "ClientWarehouse matching query does not exist."}
        for name in ("name", "add", "phone", "pin", "order", "payment_mode"):
            if not parcel.get(name):
                return 200, {**failed, "rmk": f"{name} missing", "packages": []}
        if parcel["order"] in self.orders:
            package = {"status": "Fail", "waybill": "999", "remarks": ["Duplicate order id"]}
            return 200, {**failed, "rmk": "", "packages": [package]}
        awb = f"4355100{len(self.orders)}"
        self.orders[parcel["order"]] = {
            "AWB": awb,
            "ReferenceNo": parcel["order"],
            "Status": {"Status": "Manifested", "StatusType": "UD"},
            "Scans": [],
        }
        package = {"status": "Success", "waybill": awb, "refnum": parcel["order"], "remarks": [""]}
        return 200, {"success": True, "packages": [package]}


@pytest.fixture
def clean(monkeypatch):
    cache.clear()
    for name in (
        "DELIVERY_PROVIDER",
        "DELHIVERY_API_KEY",
        "DELHIVERY_PICKUP_LOCATION",
        "DELHIVERY_TEST_MODE",
        "SHIPROCKET_EMAIL",
        "SHIPROCKET_PASSWORD",
        "SHIPROCKET_PICKUP_LOCATION",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    yield monkeypatch
    cache.clear()


@pytest.fixture
def delhivery(clean):
    clean.setenv("DELHIVERY_API_KEY", "stand-in")
    clean.setenv("DELHIVERY_PICKUP_LOCATION", "AVN Peenya")
    stand_in = StandIn()
    clean.setattr("urllib.request.urlopen", stand_in)
    return stand_in


def _shiprocket_login(env: Any) -> None:
    env.setenv("SHIPROCKET_EMAIL", "api@demo.avnnexora.invalid")
    env.setenv("SHIPROCKET_PASSWORD", "stand-in")
    env.setenv("SHIPROCKET_PICKUP_LOCATION", "Main Workshop")


def _choose(name: str) -> None:
    set_flag("courier_delhivery", name == "delhivery")
    set_flag("courier_shiprocket", name == "shiprocket")


def _owner() -> Client:
    user = User.objects.create_superuser(email="o@demo.avnnexora.invalid", password="x")
    client = Client()
    client.force_login(user)
    return client


# --- Outgoing shipment ---------------------------------------------------------------------------


def test_shipment_request_is_in_delhiverys_format(delhivery):
    order = _paid_order()
    shipment = create_shipment_for_order(
        order_id=order.pk, weight_grams=1500, dimensions_cm="30x20x10"
    )
    (body,) = delhivery.sent("/api/cmu/create.json")
    (parcel,) = body["shipments"]
    assert body["pickup_location"] == {"name": "AVN Peenya"}
    assert (parcel["order"], parcel["payment_mode"]) == (order.order_number, "Prepaid")
    assert (parcel["name"], parcel["add"]) == ("Asha Rao", "4 MG Road, Near Metro")
    assert (parcel["city"], parcel["state"], parcel["pin"]) == ("Mysuru", "Karnataka", 570001)
    assert (parcel["country"], parcel["phone"]) == ("India", "9876543210")
    assert (parcel["total_amount"], parcel["cod_amount"]) == (2341.0, 0)
    assert (parcel["products_desc"], parcel["quantity"]) == ("PLA Filament", "2")
    assert (parcel["hsn_code"], parcel["seller_gst_tin"]) == ("3916", order.seller.gstin)
    assert parcel["weight"] == "1500"  # grams
    sizes = [parcel[f"shipment_{side}"] for side in ("length", "width", "height")]
    assert sizes == [30, 20, 10]

    order.refresh_from_db()
    assert order.status == Order.STATUS_SHIPPED
    assert (shipment.awb_number, shipment.courier) == ("43551000", "Delhivery")
    assert shipment.courier_service == "delhivery"
    assert delhivery.hosts == {LIVE}


def test_characters_delhivery_refuses_are_replaced(delhivery):
    order = _paid_order()
    order.shipping_address.line1 = "Shop #4; R&D Block 50% \\ West"
    order.shipping_address.save()
    create_shipment_for_order(order_id=order.pk)
    (body,) = delhivery.sent("/api/cmu/create.json")
    assert body["shipments"][0]["add"] == "Shop 4 R and D Block 50 West, Near Metro"


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ({"success": False, "rmk": "client is not active", "packages": []}, "not active"),
        (
            {"success": False, "packages": [{"status": "Fail", "remarks": ["recharge wallet"]}]},
            "recharge wallet",
        ),
        ({"success": True, "packages": [{"status": "Success", "waybill": ""}]}, "tracking number"),
        # A real answer from Delhivery's test system, 2026-12-15.
        (
            {
                "success": False,
                "rmk": "An internal Error has occurred, Please get in touch with client support",
                "packages": [
                    {
                        "status": "Fail",
                        "waybill": "",
                        "serviceable": False,
                        "err_code": "ER0005",
                        "remarks": [
                            "Crashing while saving package due to exception suspicious "
                            "order/consignee. Package might have been partially saved."
                        ],
                    }
                ],
            },
            "suspicious order/consignee",
        ),
    ],
)
def test_refused_shipment_is_not_shipped_and_gives_the_reason(delhivery, answer, reason):
    delhivery.fail["/api/cmu/create.json"] = (200, answer)
    order = _paid_order()
    with pytest.raises(ValidationError, match=reason):
        create_shipment_for_order(order_id=order.pk)
    order.refresh_from_db()
    assert order.status == Order.STATUS_PAID
    assert Shipment.objects.get(order=order).awb_number is None


def test_lost_reply_is_recovered_without_a_second_parcel(delhivery):
    delhivery.lose_reply = True
    order = _paid_order()
    with pytest.raises(ValidationError):
        create_shipment_for_order(order_id=order.pk)
    assert create_shipment_for_order(order_id=order.pk).awb_number == "43551000"
    assert len(delhivery.sent("/api/cmu/create.json")) == 1


def test_duplicate_order_never_takes_the_number_in_the_refusal(delhivery):
    """The refusal names a number, but the reference does not say which parcel it belongs to."""
    order = _paid_order()
    delhivery.orders[order.order_number] = {}
    delhivery.fail["/api/v1/packages/json/"] = (200, {"Error": "not found"})
    with pytest.raises(ValidationError, match="Duplicate order id"):
        create_shipment_for_order(order_id=order.pk)


def test_cancelled_parcel_is_not_reused(delhivery):
    order = _paid_order()
    delhivery.orders[order.order_number] = {
        "AWB": "1",
        "ReferenceNo": order.order_number,
        "Status": {"Status": "Canceled", "StatusType": "CN"},
    }
    with pytest.raises(ValidationError, match="cancelled"):
        create_shipment_for_order(order_id=order.pk)


def test_wrong_key_and_wrong_warehouse_are_explained(delhivery, clean):
    clean.setenv("DELHIVERY_PICKUP_LOCATION", "avn peenya")  # the name is case sensitive
    with pytest.raises(ValidationError, match="DELHIVERY_PICKUP_LOCATION"):
        create_shipment_for_order(order_id=_paid_order().pk)
    delhivery.fail["/c/api/pin-codes/json/"] = (401, {})
    cache.clear()
    with pytest.raises(ValidationError, match="DELHIVERY_API_KEY"):
        create_shipment_for_order(order_id=_paid_order().pk)


def test_order_that_needs_an_eway_bill_is_stopped(delhivery):
    order = _paid_order()
    Order.objects.filter(pk=order.pk).update(
        subtotal_inr=Decimal("50000"), tax_inr=0, discount_inr=0, shipping_inr=0, total_inr=50000
    )
    with pytest.raises(ValidationError, match="e-way bill"):
        create_shipment_for_order(order_id=order.pk)
    assert delhivery.orders == {}


def test_test_mode_uses_delhiverys_test_system(delhivery, clean):
    clean.setenv("DELHIVERY_TEST_MODE", "true")
    create_shipment_for_order(order_id=_paid_order().pk)
    assert delhivery.hosts == {"staging-express.delhivery.com"}


# --- Pickup --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (datetime(2026, 12, 15, 10, 0, tzinfo=INDIA), ("2026-12-15", "14:00:00")),
        (datetime(2026, 12, 15, 13, 0, tzinfo=INDIA), ("2026-12-16", "14:00:00")),
        (datetime(2026, 12, 19, 18, 0, tzinfo=INDIA), ("2026-12-21", "14:00:00")),  # not Sunday
    ],
)
def test_one_pickup_is_requested_per_day(delhivery, clean, now, expected):
    clean.setattr("django.utils.timezone.now", lambda: now)
    create_shipment_for_order(order_id=_paid_order().pk)
    create_shipment_for_order(order_id=_paid_order().pk)
    (body,) = delhivery.sent("/fm/request/new/")
    assert (body["pickup_date"], body["pickup_time"]) == expected
    assert (body["pickup_location"], body["expected_package_count"]) == ("AVN Peenya", 1)


def test_parcel_without_pickup_request_keeps_its_number_and_warns(delhivery):
    delhivery.fail["/fm/request/new/"] = (400, {"error": "already exists"})
    shipment = create_shipment_for_order(order_id=_paid_order().pk)
    assert (shipment.status, shipment.awb_number) == (Shipment.STATUS_CREATED, "43551000")
    assert "pickup" in shipment.last_error.lower()
    assert "already exists" in shipment.last_error


# --- Returns, PIN codes, tracking ----------------------------------------------------------------


def test_return_is_a_pickup_from_the_customer(delhivery):
    order = _paid_order()
    req = approve_return_request(return_id=_return_for(order).pk)
    (body,) = delhivery.sent("/api/cmu/create.json")
    (parcel,) = body["shipments"]
    assert (parcel["payment_mode"], parcel["name"]) == ("Pickup", "Asha Rao")
    assert parcel["order"] == f"R{req.pk}-{order.order_number}"
    assert (parcel["quantity"], parcel["total_amount"]) == ("1", 1180.0)
    assert body["pickup_location"] == {"name": "AVN Peenya"}
    assert delhivery.sent("/fm/request/new/") == []  # Delhivery schedules returns itself
    assert req.return_awb == "43551000"


@pytest.mark.parametrize("answer", [TimeoutError("down"), (200, {"success": True})])
def test_no_number_is_ever_made_up(delhivery, answer):
    order = _paid_order()
    delhivery.fail["/api/cmu/create.json"] = answer
    with pytest.raises(ValidationError, match="Delhivery"):
        create_shipment_for_order(order_id=order.pk)
    ret = _return_for(order)
    with pytest.raises(ValidationError, match="Delhivery"):
        approve_return_request(return_id=ret.pk)
    ret.refresh_from_db()
    assert (ret.status, ret.return_awb) == (ReturnRequest.STATUS_REQUESTED, "")
    assert Shipment.objects.get(order=order).awb_number is None


def test_return_needs_a_pin_where_delhivery_collects(delhivery):
    delhivery.pins["570001"]["pickup"] = "N"
    ret = _return_for(_paid_order())
    with pytest.raises(ValidationError, match="570001"):
        approve_return_request(return_id=ret.pk)
    ret.refresh_from_db()
    assert ret.status == ReturnRequest.STATUS_REQUESTED


def test_pin_codes(delhivery):
    delhivery.pins["110001"] = {"pre_paid": "N", "pickup": "Y"}
    provider = get_shipping_provider()
    assert provider.check_serviceability("570001").serviceable
    assert not provider.check_serviceability("110001").serviceable
    assert not provider.check_serviceability("999999").serviceable
    assert delhivery.sent("/c/api/pin-codes/json/")[0] == {"filter_codes": "570001"}


def test_pin_under_embargo_is_not_served(delhivery):
    """Their test system, 2026-12-15: 560001 says pre_paid "Y", but a booking there is refused."""
    delhivery.pins["570001"]["remarks"] = "Embargo"
    assert not get_shipping_provider().check_serviceability("570001").serviceable
    order = _paid_order()
    with pytest.raises(ValidationError, match="does not deliver to PIN code 570001"):
        create_shipment_for_order(order_id=order.pk)
    with pytest.raises(ValidationError, match="does not collect from PIN code 570001"):
        approve_return_request(return_id=_return_for(order).pk)
    assert delhivery.sent("/api/cmu/create.json") == []


def test_outage_is_not_reported_as_deliverable(delhivery):
    """It used to answer "serviceable" for every PIN code, and remember that."""
    delhivery.fail["/c/api/pin-codes/json/"] = TimeoutError("down")
    with pytest.raises(OSError):
        get_shipping_provider().check_serviceability("999999")
    delhivery.fail.clear()
    assert not get_shipping_provider().check_serviceability("999999").serviceable


def _scan(kind: str, name: str, at: str) -> dict[str, Any]:
    detail = {"ScanType": kind, "Scan": name, "ScanDateTime": at, "ScannedLocation": "Mysuru"}
    return {"ScanDetail": detail}


def test_tracking_becomes_our_statuses(delhivery):
    order = _paid_order()
    shipment = create_shipment_for_order(order_id=order.pk)
    row = delhivery.orders[order.order_number]
    row["Scans"] = [
        _scan("UD", "Dispatched", "2026-12-16T09:00:00"),
        _scan("UD", "Manifested", "2026-12-15T09:00:00"),
        _scan("UD", "In Transit", "2026-12-15T18:00:00"),
    ]
    assert poll_active_shipments() == 3
    events = TrackingEvent.objects.filter(shipment=shipment)
    assert list(events.values_list("courier_status", flat=True)) == [
        "manifested",
        "in_transit",
        "out_for_delivery",
    ]
    row["Scans"].append(_scan("DL", "Delivered", "2026-12-16T12:00:00"))
    assert poll_active_shipments() == 1
    order.refresh_from_db()
    assert order.status == Order.STATUS_DELIVERED


def test_pending_after_going_out_for_delivery_is_a_failed_attempt(delhivery):
    """Delhivery has no word for it: the parcel is simply "Pending" again."""
    order = _paid_order()
    shipment = create_shipment_for_order(order_id=order.pk)
    delhivery.orders[order.order_number]["Scans"] = [
        _scan("UD", "Pending", "2026-12-16T07:00:00"),
        _scan("UD", "Dispatched", "2026-12-16T09:00:00"),
        _scan("UD", "Pending", "2026-12-16T19:00:00"),
        _scan("UD", "Pending", "2026-12-17T07:00:00"),
        _scan("UD", "Dispatched", "2026-12-17T09:00:00"),
        _scan("UD", "In Transit", "2026-12-17T10:00:00"),
    ]
    assert poll_active_shipments() == 6
    events = TrackingEvent.objects.filter(shipment=shipment)
    assert list(events.values_list("courier_status", flat=True)) == [
        "in_transit",
        "out_for_delivery",
        "undelivered",
        "in_transit",
        "out_for_delivery",
        "in_transit",
    ]
    order.refresh_from_db()
    assert order.status == Order.STATUS_SHIPPED


def test_parcel_coming_back_is_not_shown_as_on_its_way_or_delivered(delhivery):
    order = _paid_order()
    shipment = create_shipment_for_order(order_id=order.pk)
    delhivery.orders[order.order_number]["Scans"] = [
        _scan("RT", "In Transit", "2026-12-17T09:00:00"),
        _scan("DL", "RTO", "2026-12-18T09:00:00"),
    ]
    poll_active_shipments()
    events = TrackingEvent.objects.filter(shipment=shipment)
    assert list(events.values_list("courier_status", "mapped_order_status")) == [
        ("return_to_origin_in_transit", ""),
        ("returned_to_origin", ""),
    ]
    order.refresh_from_db()
    assert order.status == Order.STATUS_SHIPPED


def test_live_tracking_reads_delhivery_scans_and_expected_delivery(delhivery):
    from datetime import date

    from shipping.services import get_order_tracking

    order = _paid_order()
    assert order.expected_delivery_date is None
    create_shipment_for_order(order_id=order.pk)
    row = delhivery.orders[order.order_number]
    row["ExpectedDeliveryDate"] = "2026-12-22T18:00:00"
    row["Scans"] = [_scan("UD", "In Transit", "2026-12-18T10:00:00")]

    tracking = get_order_tracking(order.pk, live=True)
    assert tracking is not None
    assert len(tracking["events"]) == 1
    assert tracking["events"][0]["courier_status"] == "in_transit"
    assert tracking["events"][0]["occurred_at"] == "2026-12-18T04:30:00+00:00"
    order.refresh_from_db()
    assert order.expected_delivery_date == date(2026, 12, 22)


def test_real_answers_from_their_test_system_are_understood(delhivery):
    """Copied from a booking on Delhivery's test system, 2026-12-15. It says serviceable: false
    for a parcel it accepted, so only status and waybill count."""
    order = _paid_order()
    booked = {
        "cod_amount": 0,
        "package_count": 1,
        "packages": [
            {
                "client": "AVN NEXORA B2C-cdp",
                "cod_amount": 0,
                "payment": "Pre-paid",
                "refnum": order.order_number,
                "remarks": [""],
                "serviceable": False,
                "sort_code": None,
                "status": "Success",
                "waybill": "86849310000011",
            }
        ],
        "prepaid_count": 1,
        "success": True,
        "upload_wbn": "UPL15440991304328302288",
    }
    delhivery.fail["/api/cmu/create.json"] = (200, booked)
    shipment = create_shipment_for_order(order_id=order.pk)
    assert shipment.awb_number == "86849310000011"

    at = "2026-12-15T12:23:15.675"
    place = "BLR_Kudulu_CP (Karnataka)"
    scan = {
        "Instructions": "Manifest uploaded",
        "Scan": "Manifested",
        "ScanDateTime": at,
        "ScanType": "UD",
        "ScannedLocation": place,
        "StatusCode": "X-UCI",
        "StatusDateTime": at,
    }
    parcel = {
        "AWB": "86849310000011",
        "ReferenceNo": order.order_number,
        "PickedupDate": None,
        "Scans": [{"ScanDetail": scan}],
        "Status": {"Status": "Manifested", "StatusType": "UD", "StatusLocation": place},
    }
    answer = {"ShipmentData": [{"Shipment": parcel}]}
    delhivery.fail["/api/v1/packages/json/"] = (200, answer)
    assert poll_active_shipments() == 1
    event = TrackingEvent.objects.get(shipment=shipment)
    assert (event.courier_status, event.location) == ("manifested", place)


# --- Flags ---------------------------------------------------------------------------------------


def test_delhivery_is_on_and_shiprocket_off_to_begin_with():
    flags = dict(FeatureFlag.objects.values_list("name", "enabled"))
    assert (flags["courier_delhivery"], flags["courier_shiprocket"]) == (True, False)


def test_flag_chooses_the_courier(delhivery, clean):
    _shiprocket_login(clean)
    assert isinstance(get_shipping_provider(), DelhiveryShippingProvider)
    _choose("shiprocket")
    assert isinstance(get_shipping_provider(), ShiprocketShippingProvider)
    set_flag("courier_delhivery", True)  # both on
    assert isinstance(get_shipping_provider(), DelhiveryShippingProvider)


def test_no_flag_means_no_courier_in_production(delhivery, settings):
    settings.REQUIRE_COURIER, settings.ALLOW_FAKE_COURIER = True, False
    _choose("")
    assert isinstance(get_shipping_provider(), UnavailableShippingProvider)
    with pytest.raises(ValidationError, match="courier_delhivery"):
        create_shipment_for_order(order_id=_paid_order().pk)


def test_server_setting_overrides_the_flags(delhivery, clean):
    clean.setenv("DELIVERY_PROVIDER", "fake")
    assert isinstance(get_shipping_provider(), FakeShippingProvider)


def test_parcels_on_the_road_stay_with_their_courier_after_a_switch(delhivery, clean):
    order = _paid_order()
    create_shipment_for_order(order_id=order.pk)
    delhivery.orders[order.order_number]["Scans"] = [_scan("UD", "In Transit", "2026-12-16")]

    _shiprocket_login(clean)
    _choose("shiprocket")
    shiprocket = ShiprocketStandIn()

    def both(req: Any, timeout: int = 0) -> Any:
        return (delhivery if "delhivery" in req.full_url else shiprocket)(req, timeout)

    clean.setattr("urllib.request.urlopen", both)
    newer = create_shipment_for_order(order_id=_paid_order().pk)
    assert newer.courier_service == "shiprocket"
    shiprocket.fail[f"/courier/track/awb/{newer.awb_number}"] = (200, {"tracking_data": {}})
    assert poll_active_shipments() == 1
    assert delhivery.sent("/api/v1/packages/json/")[-1] == {"waybill": "43551000"}


def test_switching_in_django_admin_works_at_once_and_explains_itself(
    delhivery, clean, django_capture_on_commit_callbacks
):
    _shiprocket_login(clean)
    assert is_enabled("courier_shiprocket") is False  # remembered for five minutes
    client = _owner()
    flag = FeatureFlag.objects.get(name="courier_shiprocket")
    url = reverse("admin:common_featureflag_change", args=[flag.pk])
    form = {"name": flag.name, "enabled": "on", "description": flag.description}
    with django_capture_on_commit_callbacks(execute=True):
        page = client.post(url, form, follow=True)
    assert is_enabled("courier_shiprocket") is True
    assert "Both couriers are on" in page.content.decode()

    other = FeatureFlag.objects.get(name="courier_delhivery")
    with django_capture_on_commit_callbacks(execute=True):
        page = client.post(
            reverse("admin:common_featureflag_change", args=[other.pk]),
            {"name": other.name, "description": other.description},
            follow=True,
        )
    assert "New shipments now go with Shiprocket" in page.content.decode()
    assert isinstance(get_shipping_provider(), ShiprocketShippingProvider)


def test_admin_warns_when_the_chosen_courier_has_no_login(clean):
    client = _owner()
    flag = FeatureFlag.objects.get(name="courier_delhivery")
    form = {"name": flag.name, "enabled": "on", "description": flag.description}
    page = client.post(
        reverse("admin:common_featureflag_change", args=[flag.pk]), form, follow=True
    ).content.decode()
    assert "DELHIVERY_API_KEY" in page


def test_flag_list_shows_what_each_flag_does():
    assert "description" in admin.site._registry[FeatureFlag].list_display


# --- Start-up check ------------------------------------------------------------------------------


def test_check_accepts_either_courier_without_the_database(clean, settings):
    settings.REQUIRE_COURIER, settings.ALLOW_FAKE_COURIER = True, False
    (error,) = check_courier(None)
    assert error.id == "avn.E003"
    assert "DELHIVERY_PICKUP_LOCATION" in error.msg
    clean.setenv("DELHIVERY_API_KEY", "stand-in")
    clean.setenv("DELHIVERY_PICKUP_LOCATION", "AVN Peenya")
    assert check_courier(None) == []


def test_production_refuses_delhiverys_test_system(delhivery, clean, settings):
    settings.REQUIRE_COURIER, settings.ALLOW_FAKE_COURIER = True, False
    clean.setenv("DELHIVERY_TEST_MODE", "true")
    assert [e.id for e in check_courier(None)] == ["avn.E003"]
    assert isinstance(get_shipping_provider(), UnavailableShippingProvider)


def test_a_silent_courier_does_not_keep_every_customer_waiting(delhivery, clean, caplog):
    """Each customer waited 30 seconds; twelve of them stopped the shop for everybody."""
    clock, waits = [0.0], []

    def hang(req: Any, timeout: int = 0) -> Any:
        waits.append(timeout)
        clock[0] += timeout
        raise TimeoutError("no answer")

    clean.setattr("shipping.services.time.monotonic", lambda: clock[0])
    clean.setattr("urllib.request.urlopen", hang)

    first = estimate_delivery_for_pin("570001", weight_grams=4000)
    assert sum(waits) == 8
    assert (first["serviceable"], first["shipping_inr"]) == (True, Decimal("189.00"))
    second = estimate_delivery_for_pin("570002", weight_grams=4000)
    assert sum(waits) == 8  # the next customer gets our own price at once
    assert second["shipping_inr"] == Decimal("189.00")
    assert [r.message for r in caplog.records if r.levelname == "ERROR"] == [
        "The courier does not answer: customers pay our own delivery price"
    ]

    clean.setattr("urllib.request.urlopen", delhivery)
    cache.delete("courier:silent:delhivery")  # a minute later
    assert estimate_delivery_for_pin("570001")["carrier"] == "Delhivery Standard"


def test_a_quick_refusal_does_not_stop_the_courier_for_others(delhivery):
    delhivery.fail["/c/api/pin-codes/json/"] = (500, {})
    assert estimate_delivery_for_pin("570001")["carrier"] == "Standard"
    delhivery.fail.clear()
    assert estimate_delivery_for_pin("570001")["carrier"] == "Delhivery Standard"
