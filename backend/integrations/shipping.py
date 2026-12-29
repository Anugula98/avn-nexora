from __future__ import annotations

import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from common.services import is_enabled


class ShippingProviderError(OSError):
    """The courier refused, could not be reached or is not set up. The text is for staff.

    An OSError, so checkout treats it like any courier outage (flat shipping charge).
    """


@dataclass(frozen=True)
class ServiceabilityResult:
    serviceable: bool
    reason: str
    estimated_days: int = 0


@dataclass(frozen=True)
class ShippingRateQuote:
    carrier: str
    rate_inr: Decimal
    estimated_days: int


def delivery_price_for_weight(weight_grams: int) -> Decimal:
    """What the customer pays for delivery (PROD-112, owner 2026-12-21).

    70 up to 500 g, 99 up to 2 kg, 149 up to 3 kg, then DELIVERY_PRICE_PER_EXTRA_KG
    (40) for every started kilogram above 3 kg.
    """
    if weight_grams <= 500:
        return Decimal("70.00")
    if weight_grams <= 2000:
        return Decimal("99.00")
    extra_kg = max(0, math.ceil((weight_grams - 3000) / 1000))
    per_kg = Decimal(str(settings.DELIVERY_PRICE_PER_EXTRA_KG)).quantize(Decimal("0.01"))
    return Decimal("149.00") + per_kg * extra_kg


class ShippingProvider(ABC):
    """Abstract interface for shipping & logistics providers."""

    # Stored with each shipment, so its tracking stays with the courier that has the parcel.
    code = ""
    timeout_seconds = 10
    max_retries = 2

    def hurry(self) -> None:
        """A customer waits for the answer: give up after about 8 seconds instead of 30."""
        self.timeout_seconds, self.max_retries = 4, 1

    @abstractmethod
    def check_serviceability(self, pin_code: str) -> ServiceabilityResult:
        """Check whether delivery is available to the given PIN code."""

    @abstractmethod
    def get_rates(self, pin_code: str, weight_grams: int) -> list[ShippingRateQuote]:
        """Return available shipping rates for a PIN code and package weight."""

    @abstractmethod
    def create_shipment(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        """Create a shipment and return its tracking number (``awb``), ``courier``, ``label_url``
        and a ``warning`` for staff. Raises when the courier gives no tracking number.

        ``payload`` is built by ``shipping.services.courier_payload``.
        """

    @abstractmethod
    def track(self, awb: str) -> list[dict[str, str]]:
        """Fetch tracking events for an AWB."""

    def track_details(self, awb: str) -> dict[str, Any]:
        """Fetch live tracking events and optional expected_delivery_date (YYYY-MM-DD)."""
        return {"events": self.track(awb), "expected_delivery_date": ""}

    @abstractmethod
    def create_return(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        """Book a reverse pickup: ``return_awb``, ``status`` and a ``warning`` for staff."""


class FakeShippingProvider(ShippingProvider):
    """Deterministic fake shipping provider for tests and local development."""

    code = "fake"
    UNSERVICEABLE_PINS = {"000000", "999999"}

    def check_serviceability(self, pin_code: str) -> ServiceabilityResult:
        cleaned = pin_code.strip()
        if not re.match(r"^\d{6}$", cleaned):
            return ServiceabilityResult(serviceable=False, reason="PIN code must be 6 digits.")
        if cleaned in self.UNSERVICEABLE_PINS or cleaned.startswith("00"):
            return ServiceabilityResult(
                serviceable=False, reason=f"PIN code {cleaned} is currently unserviceable."
            )
        days = 3 if cleaned.startswith(("56", "40", "11")) else 5
        return ServiceabilityResult(serviceable=True, reason="Serviceable", estimated_days=days)

    def get_rates(self, pin_code: str, weight_grams: int) -> list[ShippingRateQuote]:
        svc = self.check_serviceability(pin_code)
        if not svc.serviceable:
            return []
        base = Decimal("99.00") if weight_grams <= 2000 else Decimal("199.00")
        return [
            ShippingRateQuote(
                carrier="Standard Surface",
                rate_inr=base,
                estimated_days=svc.estimated_days,
            )
        ]

    def create_shipment(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        return {"awb": f"AWB-{order_number}", "courier": "Standard Surface", "label_url": ""}

    def track(self, awb: str) -> list[dict[str, str]]:
        return [{"status": "in_transit", "location": "Bengaluru Hub", "awb": awb}]

    def create_return(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        return {"return_awb": f"RET-{order_number}", "status": "pickup_scheduled"}


class UnavailableShippingProvider(ShippingProvider):
    """Used where a real courier is required but not set up: every call fails with the reason."""

    def __init__(self, reason: str) -> None:
        self.reason = reason

    def check_serviceability(self, pin_code: str) -> ServiceabilityResult:
        raise ShippingProviderError(self.reason)

    def get_rates(self, pin_code: str, weight_grams: int) -> list[ShippingRateQuote]:
        raise ShippingProviderError(self.reason)

    def create_shipment(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        raise ShippingProviderError(self.reason)

    def track(self, awb: str) -> list[dict[str, str]]:
        raise ShippingProviderError(self.reason)

    def create_return(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        raise ShippingProviderError(self.reason)


def _shiprocket_reason(body: Any) -> str:
    """The reason in a Shiprocket error answer; it arrives in several shapes."""
    if not isinstance(body, dict):
        return ""
    parts = [str(body["message"])] if body.get("message") else []
    errors = body.get("errors")
    if isinstance(errors, dict):
        for value in errors.values():
            parts += [str(v) for v in value] if isinstance(value, list) else [str(value)]
    response = body.get("response")
    data = response.get("data") if isinstance(response, dict) else response
    if isinstance(data, dict):
        data = data.get("awb_assign_error")
    if data:
        parts.append(str(data))
    return " ".join(parts)


def _phone(raw: str) -> str:
    """A ten-digit Indian number, without +91 or a leading 0."""
    digits = re.sub(r"\D", "", raw)
    if len(digits) > 10:
        digits = re.sub(r"^(0091|091|91|0)(?=\d{10}$)", "", digits)
    if len(digits) != 10:
        raise ShippingProviderError("The delivery address needs a ten-digit phone number.")
    return digits


def box_size(raw: str) -> tuple[float, float, float]:
    sizes = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", raw)]
    if len(sizes) != 3 or min(sizes) <= 0.5:
        raise ShippingProviderError(
            f"Box size '{raw}' is not valid. Write length x breadth x height in cm, e.g. 30x20x10."
        )
    return sizes[0], sizes[1], sizes[2]


class ShiprocketShippingProvider(ShippingProvider):
    """Shiprocket's REST API (https://apidocs.shiprocket.in).

    A shipment takes several calls: create the order, assign a tracking number (AWB), book the
    pickup, make the label. The order answer never has a tracking number. A failed or lost call is
    safe to repeat: the next attempt first looks up what Shiprocket already has for the order.
    """

    code = "shiprocket"
    BASE_URL = "https://apiv2.shiprocket.in/v1/external"
    TOKEN_CACHE_KEY = "shiprocket:auth_token"  # noqa: S105

    def __init__(
        self,
        email: str,
        password: str,
        pickup_location: str = "",
        timeout_seconds: int = 10,
        max_retries: int = 2,
    ) -> None:
        self.email = email
        self.password = password
        self.pickup_location = pickup_location
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    def _send(self, req: urllib.request.Request) -> Any:
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:  # noqa: S310
            return json.loads(resp.read().decode("utf-8"))

    def _get_token(self, force_refresh: bool = False) -> str:
        if not force_refresh:
            cached = cache.get(self.TOKEN_CACHE_KEY)
            if cached:
                return str(cached)
        body = json.dumps({"email": self.email, "password": self.password}).encode("utf-8")
        req = urllib.request.Request(  # noqa: S310
            f"{self.BASE_URL}/auth/login",
            data=body,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            token = str(self._send(req)["token"])
        except urllib.error.HTTPError as exc:
            raise ShippingProviderError(f"Shiprocket sign-in was refused ({exc.code}).") from exc
        except (OSError, ValueError, KeyError) as exc:
            raise ShippingProviderError("Shiprocket sign-in did not answer.") from exc
        cache.set(self.TOKEN_CACHE_KEY, token, timeout=9 * 86400)
        return token

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        """Only reads are repeated after an outage: a lost answer to a write may have worked."""
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        refresh = False
        attempt = 0
        while True:
            token = self._get_token(force_refresh=refresh)
            req = urllib.request.Request(  # noqa: S310
                f"{self.BASE_URL}{path}",
                data=data,
                method=method,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )
            attempt += 1
            may_repeat = attempt <= self.max_retries
            try:
                return self._send(req)
            except urllib.error.HTTPError as exc:
                if exc.code == 401 and may_repeat and not refresh:
                    refresh = True
                    continue
                if exc.code < 500 or method != "GET" or not may_repeat:
                    raise ShippingProviderError(
                        f"Shiprocket answered {exc.code}. {self._reason(exc)}".strip()
                    ) from exc
            except (OSError, ValueError) as exc:
                if method != "GET" or not may_repeat:
                    raise ShippingProviderError(
                        "Shiprocket did not answer. Try again: nothing is booked twice."
                    ) from exc
            time.sleep(0.2 * (2 ** (attempt - 1)))

    @staticmethod
    def _reason(exc: urllib.error.HTTPError) -> str:
        try:
            return _shiprocket_reason(json.loads(exc.read().decode("utf-8")))
        except (OSError, ValueError):
            return ""

    def _pickup_address(self) -> dict[str, Any]:
        """The saved Shiprocket pickup location parcels leave from and returns come back to."""
        if not self.pickup_location:
            raise ShippingProviderError("SHIPROCKET_PICKUP_LOCATION is not set.")
        cache_key = "shiprocket:pickup_location"
        cached = cache.get(cache_key)
        if cached and cached.get("pickup_location") == self.pickup_location:
            return dict(cached)
        data = self._request("GET", "/settings/company/pickup")
        for row in (data.get("data") or {}).get("shipping_address") or []:
            if str(row.get("pickup_location", "")).strip() == self.pickup_location:
                cache.set(cache_key, row, timeout=3600)
                return dict(row)
        raise ShippingProviderError(
            f"Shiprocket has no pickup location named '{self.pickup_location}'. "
            "Add it there, or correct SHIPROCKET_PICKUP_LOCATION."
        )

    def check_serviceability(self, pin_code: str) -> ServiceabilityResult:
        cleaned = pin_code.strip()
        cache_key = f"shiprocket:svc:{cleaned}"
        cached = cache.get(cache_key)
        if cached is not None:
            return ServiceabilityResult(**cached)

        query = urllib.parse.urlencode(
            {
                "pickup_postcode": self._pickup_address()["pin_code"],
                "delivery_postcode": cleaned,
                "weight": 1,
                "cod": 0,
            }
        )
        data = self._request("GET", f"/courier/serviceability/?{query}")
        couriers = (data.get("data") or {}).get("available_courier_companies") or []
        if not couriers:
            res = ServiceabilityResult(serviceable=False, reason="PIN code not serviceable.")
        else:
            days = int(couriers[0].get("estimated_delivery_days") or 5)
            res = ServiceabilityResult(serviceable=True, reason="Serviceable", estimated_days=days)
        cache.set(
            cache_key,
            {
                "serviceable": res.serviceable,
                "reason": res.reason,
                "estimated_days": res.estimated_days,
            },
            timeout=300,
        )
        return res

    def get_rates(self, pin_code: str, weight_grams: int) -> list[ShippingRateQuote]:
        svc = self.check_serviceability(pin_code)
        if not svc.serviceable:
            return []
        return [
            ShippingRateQuote(
                carrier="Shiprocket Surface",
                rate_inr=Decimal("99.00") if weight_grams <= 2000 else Decimal("199.00"),
                estimated_days=svc.estimated_days,
            )
        ]

    def _parcel(self, reference: str, payload: dict[str, Any]) -> dict[str, Any]:
        """The fields that outgoing and return orders share."""
        length, breadth, height = box_size(str(payload["dimensions_cm"]))
        return {
            "order_id": reference,
            "order_date": timezone.localtime(payload["order_date"]).strftime("%Y-%m-%d %H:%M"),
            "order_items": [
                {
                    "name": item["name"],
                    "sku": item["sku"],
                    "units": item["quantity"],
                    "selling_price": float(item["price_with_tax_inr"]),
                    "hsn": item["hsn_code"],
                }
                for item in payload["items"]
            ],
            "payment_method": "Prepaid",  # the shop has no cash on delivery
            "sub_total": float(payload["total_inr"]),
            "length": length,
            "breadth": breadth,
            "height": height,
            "weight": payload["weight_grams"] / 1000,
        }

    @staticmethod
    def _customer(prefix: str, payload: dict[str, Any]) -> dict[str, Any]:
        address = payload["address"]
        if not address:
            raise ShippingProviderError("The order has no delivery address.")
        return {
            f"{prefix}_customer_name": address["recipient_name"],
            f"{prefix}_last_name": "",
            f"{prefix}_address": address["line1"],
            f"{prefix}_address_2": address["line2"],
            f"{prefix}_city": address["city"][:30],
            f"{prefix}_pincode": int(address["pin_code"]),
            f"{prefix}_state": address["state"],
            f"{prefix}_country": "India",
            f"{prefix}_email": payload["customer_email"],
            f"{prefix}_phone": _phone(address["phone"]),
        }

    def _find_shipment(self, reference: str, list_path: str, query: dict[str, Any]) -> int | None:
        """The shipment Shiprocket already has for our reference, from an earlier attempt."""
        data = self._request("GET", f"{list_path}?{urllib.parse.urlencode(query)}")
        for row in data.get("data") or []:
            if str(row.get("channel_order_id")) != reference:
                continue
            if str(row.get("status", "")).upper() in ("CANCELED", "CANCELLED"):
                raise ShippingProviderError(
                    f"Order {reference} was cancelled in Shiprocket, which does not accept the "
                    "same order number again. Book this parcel in Shiprocket itself."
                )
            for shipment in row.get("shipments") or []:
                return int(shipment["id"])
        return None

    def _book(
        self, shipment_id: int | None, create_path: str, body: dict[str, Any], *, is_return: bool
    ) -> tuple[int, str, str, str]:
        """Return shipment id, tracking number, courier name and a warning for staff."""
        if shipment_id is None:
            created = self._request("POST", create_path, body)
            if not created.get("shipment_id"):
                raise ShippingProviderError(
                    f"Shiprocket did not create the shipment. {_shiprocket_reason(created)}".strip()
                )
            shipment_id = int(created["shipment_id"])
            known: dict[str, Any] = {}
        else:
            known = self._request("GET", f"/shipments/{shipment_id}").get("data") or {}

        awb, courier = known.get("awb"), known.get("courier")
        if not awb:
            request: dict[str, Any] = {"shipment_id": shipment_id}
            if is_return:
                request["is_return"] = 1
            answer = self._request("POST", "/courier/assign/awb", request)
            response = answer.get("response")
            data = response.get("data") if isinstance(response, dict) else None
            if not isinstance(data, dict) or not data.get("awb_code"):
                raise ShippingProviderError(
                    f"Shiprocket gave no tracking number. {_shiprocket_reason(answer)}".strip()
                )
            awb, courier = data["awb_code"], data.get("courier_name")

        # The parcel has its number now; a failed pickup booking must not throw that away.
        warning = ""
        if not known.get("pickup_generated_date"):
            try:
                booked = self._request(
                    "POST", "/courier/generate/pickup", {"shipment_id": [shipment_id]}
                )
                if not booked.get("pickup_status"):
                    warning = f"Book the pickup in Shiprocket. {_shiprocket_reason(booked)}".strip()
            except ShippingProviderError as exc:
                warning = f"Book the pickup in Shiprocket. {exc}"
        return shipment_id, str(awb), str(courier or "Shiprocket"), warning

    def create_shipment(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        customer = self._customer("billing", payload)
        customer["billing_phone"] = int(customer["billing_phone"])
        body = {
            **self._parcel(order_number, payload),
            **customer,
            "shipping_is_billing": True,
            "pickup_location": self._pickup_address()["pickup_location"],
        }
        shipment_id, awb, courier, warning = self._book(
            self._find_shipment(order_number, "/orders", {"search": order_number}),
            "/orders/create/adhoc",
            body,
            is_return=False,
        )
        try:
            label = self._request(
                "POST", "/courier/generate/label", {"shipment_id": [shipment_id]}
            ).get("label_url")
        except ShippingProviderError:
            label = ""  # staff can print it from Shiprocket
        return {"awb": awb, "courier": courier, "label_url": str(label or ""), "warning": warning}

    def track(self, awb: str) -> list[dict[str, str]]:
        """Oldest first, so an event keeps its position when Shiprocket adds newer ones."""
        data = self._request("GET", f"/courier/track/awb/{urllib.parse.quote(awb, safe='')}")
        activities = (data.get("tracking_data") or {}).get("shipment_track_activities") or []
        return [
            {
                "status": str(a.get("sr-status-label", "in_transit")).lower(),
                "location": str(a.get("location", "")),
                "awb": awb,
            }
            for a in reversed(activities)
        ]

    def create_return(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        reference = f"R{payload['return_id']}-{order_number}"
        ours = self._pickup_address()
        body = {
            **self._parcel(reference, payload),
            **self._customer("pickup", payload),
            "shipping_customer_name": ours["name"],
            "shipping_address": ours["address"],
            "shipping_address_2": ours.get("address_2") or "",
            "shipping_city": ours["city"],
            "shipping_state": ours["state"],
            "shipping_country": ours.get("country") or "India",
            "shipping_pincode": int(ours["pin_code"]),
            "shipping_email": ours.get("email") or "",
            "shipping_phone": int(_phone(str(ours["phone"]))),
        }
        since = (timezone.localdate() - timedelta(days=30)).isoformat()
        _, awb, _, warning = self._book(
            self._find_shipment(
                reference, "/orders/processing/return", {"from": since, "per_page": 100}
            ),
            "/orders/create/return",
            body,
            is_return=True,
        )
        return {"return_awb": awb, "status": "pickup_scheduled", "warning": warning}


def _delhivery_text(value: str) -> str:
    """Delhivery refuses these characters: & # % ; and the backslash."""
    return " ".join(re.sub(r"[#%;\\]", " ", value.replace("&", " and ")).split())


def _delhivery_status(kind: str, name: str) -> str:
    """Our status for a Delhivery scan. The same name means something else on the way back."""
    status = re.sub(r"[^a-z]+", "_", name.lower().replace("\u00ad", "")).strip("_")
    if kind == "RT":
        return f"return_to_origin_{status}"
    if kind == "DL" and status == "rto":
        return "returned_to_origin"
    if kind == "UD":
        return {"dispatched": "out_for_delivery", "pending": "in_transit"}.get(status, status)
    return status


class DelhiveryShippingProvider(ShippingProvider):
    """Delhivery's B2C API (https://delhivery-express-api-doc.readme.io).

    One call creates the parcel and returns its tracking number (waybill). A lost answer is safe to
    repeat: the next attempt first looks for a parcel with our order number.
    """

    code = "delhivery"
    LIVE_URL = os.environ.get("DELHIVERY_LIVE_URL", "https://track.delhivery.com").rstrip("/")
    TEST_URL = os.environ.get("DELHIVERY_TEST_URL", "https://staging-express.delhivery.com").rstrip("/")
    EWAY_BILL_FROM_INR = Decimal("50000")

    def __init__(
        self,
        api_key: str,
        pickup_location: str = "",
        test_mode: bool = False,
        timeout_seconds: int = 10,
        max_retries: int = 2,
    ) -> None:
        self.api_key = api_key
        self.pickup_location = pickup_location
        self.base_url = self.TEST_URL if test_mode else self.LIVE_URL
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    def _request(self, method: str, path: str, data: bytes | None = None) -> Any:
        """Only reads are repeated after an outage: a lost answer to a write may have worked."""
        attempt = 0
        while True:
            req = urllib.request.Request(  # noqa: S310
                f"{self.base_url}{path}",
                data=data,
                method=method,
                headers={
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            )
            attempt += 1
            may_repeat = method == "GET" and attempt <= self.max_retries
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:  # noqa: S310
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                if exc.code >= 500 and may_repeat:
                    time.sleep(0.2 * (2 ** (attempt - 1)))
                    continue
                reason = self._reason(exc)
                if exc.code in (401, 403) and "pickup" not in reason.lower():
                    reason = "Check DELHIVERY_API_KEY."
                raise ShippingProviderError(
                    f"Delhivery answered {exc.code}. {reason}".strip()
                ) from exc
            except (OSError, ValueError) as exc:
                if not may_repeat:
                    raise ShippingProviderError(
                        "Delhivery did not answer. Try again: nothing is booked twice."
                    ) from exc
                time.sleep(0.2 * (2 ** (attempt - 1)))

    @staticmethod
    def _reason(exc: urllib.error.HTTPError) -> str:
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except (OSError, ValueError):
            return ""
        return " ".join(str(v) for v in body.values()) if isinstance(body, dict) else ""

    def _pin(self, pin_code: str) -> dict[str, Any]:
        """Delhivery's entry for a PIN code; empty when it does not go there.

        A remark ("Embargo") means not for now, even when pre_paid and pickup say "Y".
        """
        cache_key = f"delhivery:pin:{pin_code}"
        cached = cache.get(cache_key)
        if cached is not None:
            return dict(cached)
        query = urllib.parse.urlencode({"filter_codes": pin_code})
        rows = self._request("GET", f"/c/api/pin-codes/json/?{query}").get("delivery_codes") or []
        entry = dict(rows[0].get("postal_code") or {}) if rows else {}
        found = {name: entry.get(name) for name in ("pre_paid", "pickup")}
        if not entry or entry.get("remarks"):
            found = {}
        cache.set(cache_key, found, timeout=300)
        return found

    def check_serviceability(self, pin_code: str) -> ServiceabilityResult:
        cleaned = pin_code.strip()
        if not re.match(r"^\d{6}$", cleaned):
            return ServiceabilityResult(serviceable=False, reason="PIN code must be 6 digits.")
        if self._pin(cleaned).get("pre_paid") != "Y":
            return ServiceabilityResult(
                serviceable=False, reason=f"PIN code {cleaned} not serviceable."
            )
        days = 3 if cleaned.startswith(("11", "12", "40", "56")) else 5
        return ServiceabilityResult(serviceable=True, reason="Serviceable", estimated_days=days)

    def get_rates(self, pin_code: str, weight_grams: int) -> list[ShippingRateQuote]:
        """Our own prices by weight, not Delhivery's."""
        svc = self.check_serviceability(pin_code)
        if not svc.serviceable:
            return []
        return [
            ShippingRateQuote(
                carrier="Delhivery Standard",
                rate_inr=delivery_price_for_weight(weight_grams),
                estimated_days=svc.estimated_days,
            )
        ]

    def _find_waybill(self, reference: str) -> str:
        """The tracking number Delhivery already gave our order number, from an earlier attempt."""
        query = urllib.parse.urlencode({"ref_ids": reference})
        data = self._request("GET", f"/api/v1/packages/json/?{query}")
        for row in data.get("ShipmentData") or []:
            parcel = row.get("Shipment") or {}
            if str(parcel.get("ReferenceNo")) != reference:
                continue
            if (parcel.get("Status") or {}).get("StatusType") == "CN":
                raise ShippingProviderError(
                    f"Order {reference} was cancelled in Delhivery, which does not accept the "
                    "same order number again. Book this parcel in Delhivery itself."
                )
            return str(parcel.get("AWB") or "")
        return ""

    def _book(self, reference: str, payload: dict[str, Any], *, is_return: bool) -> str:
        """Create the parcel, unless an earlier attempt already did; return its waybill."""
        if not self.pickup_location:
            raise ShippingProviderError("DELHIVERY_PICKUP_LOCATION is not set.")
        address = payload["address"]
        if not address:
            raise ShippingProviderError("The order has no delivery address.")
        if payload["total_inr"] >= self.EWAY_BILL_FROM_INR:
            raise ShippingProviderError(
                "A parcel worth 50,000 rupees or more needs an e-way bill, which the app cannot "
                "send. Book this parcel in Delhivery itself."
            )
        phone = _phone(address["phone"])
        length, breadth, height = box_size(str(payload["dimensions_cm"]))
        if self._pin(address["pin_code"]).get("pickup" if is_return else "pre_paid") != "Y":
            raise ShippingProviderError(
                f"Delhivery does not {'collect from' if is_return else 'deliver to'} "
                f"PIN code {address['pin_code']}."
            )
        if found := self._find_waybill(reference):
            return found

        items = payload["items"]
        hsn_codes = dict.fromkeys(item["hsn_code"] for item in items if item["hsn_code"])
        parcel = {
            "order": reference,
            "order_date": timezone.localtime(payload["order_date"]).strftime("%Y-%m-%d %H:%M:%S"),
            # A return is collected from the customer and goes to the pickup location.
            "payment_mode": "Pickup" if is_return else "Prepaid",
            "name": _delhivery_text(address["recipient_name"]),
            "add": _delhivery_text(", ".join(filter(None, (address["line1"], address["line2"])))),
            "city": _delhivery_text(address["city"]),
            "state": _delhivery_text(address["state"]),
            "country": "India",
            "pin": int(address["pin_code"]),
            "phone": phone,
            "products_desc": _delhivery_text(", ".join(item["name"] for item in items))[:256],
            "quantity": str(sum(item["quantity"] for item in items)),
            "hsn_code": ",".join(hsn_codes),
            "total_amount": float(payload["total_inr"]),
            "cod_amount": 0,
            "seller_name": _delhivery_text(payload["seller"]["name"]),
            "seller_gst_tin": payload["seller"]["gstin"],
            "weight": str(payload["weight_grams"]),
            "shipment_length": math.ceil(length),
            "shipment_width": math.ceil(breadth),
            "shipment_height": math.ceil(height),
            "shipping_mode": "Surface",
        }
        warehouse = {"name": self.pickup_location}
        body = json.dumps({"shipments": [parcel], "pickup_location": warehouse})
        form = urllib.parse.urlencode({"format": "json", "data": body}).encode("ascii")
        answer = self._request("POST", "/api/cmu/create.json", form)
        packages = answer.get("packages") or []
        package = packages[0] if packages else {}
        if package.get("status") == "Success" and package.get("waybill"):
            return str(package["waybill"])
        remarks = package.get("remarks") or []
        remarks = [remarks] if isinstance(remarks, str) else remarks
        reason = " ".join(str(r) for r in (*remarks, answer.get("rmk") or "") if r)
        if "ClientWarehouse" in reason:
            reason = (
                f"It has no pickup location named '{self.pickup_location}' (capital letters "
                "count). Correct DELHIVERY_PICKUP_LOCATION."
            )
        raise ShippingProviderError(f"Delhivery gave no tracking number. {reason}".strip())

    def _request_pickup(self) -> str:
        """Ask Delhivery to come, once per day: one visit collects everything that is ready.

        Returns a warning for staff when that did not work.
        """
        now = timezone.localtime()
        day = now.date() if now.hour < 12 else now.date() + timedelta(days=1)
        if day.weekday() == 6:
            day += timedelta(days=1)
        cache_key = f"delhivery:pickup:{self.pickup_location}:{day}".replace(" ", "_")
        if cache.get(cache_key):
            return ""
        body = {
            "pickup_location": self.pickup_location,
            "pickup_date": day.isoformat(),
            "pickup_time": "14:00:00",
            "expected_package_count": 1,
        }
        try:
            self._request("POST", "/fm/request/new/", json.dumps(body).encode("utf-8"))
        except ShippingProviderError as exc:
            return f"Check in Delhivery that a pickup is booked. {exc}"
        cache.set(cache_key, True, timeout=3 * 86400)
        return ""

    def create_shipment(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        awb = self._book(order_number, payload, is_return=False)
        # The label is printed from Delhivery's own panel: its API gives data, not a document.
        return {
            "awb": awb,
            "courier": "Delhivery",
            "label_url": "",
            "warning": self._request_pickup(),
        }

    def track_details(self, awb: str) -> dict[str, Any]:
        """Fetch live Delhivery scans (oldest first) and expected delivery date."""
        query = urllib.parse.urlencode({"waybill": awb})
        data = self._request("GET", f"/api/v1/packages/json/?{query}")
        rows = data.get("ShipmentData") or []
        shipment = (rows[0].get("Shipment") or {}) if rows else {}
        raw_edd = str(
            shipment.get("ExpectedDeliveryDate") or shipment.get("PromisedDeliveryDate") or ""
        ).strip()
        edd = raw_edd[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", raw_edd) else ""
        scans = shipment.get("Scans") or []
        details = [scan.get("ScanDetail") or {} for scan in scans]
        details.sort(key=lambda d: str(d.get("ScanDateTime", "")))
        events = [
            {
                "status": _delhivery_status(str(d.get("ScanType", "")), str(d.get("Scan", ""))),
                "location": str(d.get("ScannedLocation") or "")[:150],
                "description": str(d.get("Instructions") or d.get("Scan") or "")[:255],
                "occurred_at": str(d.get("ScanDateTime") or ""),
                "awb": awb,
            }
            for d in details
        ]
        # A parcel that is "Pending" again after it went out for delivery was not delivered.
        for before, scan, event in zip(details, details[1:], events[1:], strict=False):
            if (
                event["status"] == "in_transit"
                and str(scan.get("Scan", "")).strip().lower() == "pending"
                and _delhivery_status(str(before.get("ScanType", "")), str(before.get("Scan", "")))
                == "out_for_delivery"
            ):
                event["status"] = "undelivered"
        return {"events": events, "expected_delivery_date": edd}

    def track(self, awb: str) -> list[dict[str, str]]:
        """Oldest first, so an event keeps its position when newer ones arrive."""
        return self.track_details(awb)["events"]

    def create_return(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        awb = self._book(f"R{payload['return_id']}-{order_number}", payload, is_return=True)
        return {"return_awb": awb, "status": "pickup_scheduled"}


# Each has an admin flag courier_<name>. When both are on, the first one here is used.
COURIERS = {
    "delhivery": ("DELHIVERY_API_KEY", "DELHIVERY_PICKUP_LOCATION"),
    "shiprocket": ("SHIPROCKET_EMAIL", "SHIPROCKET_PASSWORD", "SHIPROCKET_PICKUP_LOCATION"),
}


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def server_courier() -> str:
    """DELIVERY_PROVIDER overrides the admin flags. Development sets it to "fake"."""
    return _env("DELIVERY_PROVIDER").lower()


def chosen_courier() -> str:
    """The courier for new shipments; empty when no flag is on."""
    if override := server_courier():
        return override
    return next((name for name in COURIERS if is_enabled(f"courier_{name}")), "")


def courier_problem(name: str) -> str:
    """Why this courier cannot be used, for the start-up check and for staff."""
    if not name:
        return "No courier is on. Turn on courier_delhivery or courier_shiprocket in Feature flags."
    if name not in COURIERS:
        return f"No real courier is set up (DELIVERY_PROVIDER is '{name}')."
    missing = [setting for setting in COURIERS[name] if not _env(setting)]
    if missing:
        return f"The courier {name.title()} is not set up. Missing: {', '.join(missing)}."
    if name == "delhivery" and _delhivery_test_mode() and settings.REQUIRE_COURIER:
        return "The courier Delhivery is in test mode: no parcel would be collected."
    return ""


def delivery_estimate(weight_grams: int | None) -> Decimal | None:
    """Delivery price to show before checkout, or None when it cannot be known yet.

    Only our own Delhivery prices are known in advance; another courier prices at checkout.
    A missing weight counts as 1 kg, as at checkout.
    """
    if chosen_courier() != "delhivery":
        return None
    return delivery_price_for_weight(weight_grams or 1000)


def _delhivery_test_mode() -> bool:
    return _env("DELHIVERY_TEST_MODE").lower() in ("true", "1")


def get_shipping_provider(name: str | None = None) -> ShippingProvider:
    """The chosen courier, or the named one (for a parcel it already has).

    Without its login: the fake one in development and tests, and no shipping at all where
    REQUIRE_COURIER is set (production settings).
    """
    name = chosen_courier() if name is None else name
    problem = courier_problem(name)
    if problem and settings.REQUIRE_COURIER and not settings.ALLOW_FAKE_COURIER:
        return UnavailableShippingProvider(problem)
    if name == "delhivery" and _env("DELHIVERY_API_KEY"):
        return DelhiveryShippingProvider(
            api_key=_env("DELHIVERY_API_KEY"),
            pickup_location=_env("DELHIVERY_PICKUP_LOCATION"),
            test_mode=_delhivery_test_mode(),
        )
    if name == "shiprocket" and _env("SHIPROCKET_EMAIL") and _env("SHIPROCKET_PASSWORD"):
        return ShiprocketShippingProvider(
            email=_env("SHIPROCKET_EMAIL"),
            password=_env("SHIPROCKET_PASSWORD"),
            pickup_location=_env("SHIPROCKET_PICKUP_LOCATION"),
        )
    return FakeShippingProvider()
