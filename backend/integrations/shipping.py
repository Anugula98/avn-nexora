from __future__ import annotations

import json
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


class ShippingProvider(ABC):
    """Abstract interface for shipping & logistics providers."""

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

    @abstractmethod
    def create_return(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        """Book a reverse pickup: ``return_awb``, ``status`` and a ``warning`` for staff."""


class FakeShippingProvider(ShippingProvider):
    """Deterministic fake shipping provider for tests and local development."""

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


def _box_size(raw: str) -> tuple[float, float, float]:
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
        length, breadth, height = _box_size(str(payload["dimensions_cm"]))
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


class DelhiveryShippingProvider(ShippingProvider):
    """Delhivery API implementation for shipping/delivery tracking."""

    BASE_URL = "https://track.delhivery.com/api"

    def __init__(
        self,
        api_key: str,
        timeout_seconds: int = 10,
        max_retries: int = 2,
    ) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            data = json.dumps(payload).encode("utf-8") if payload is not None else None
            req = urllib.request.Request(  # noqa: S310
                f"{self.BASE_URL}{path}",
                data=data,
                method=method,
                headers={
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": "application/json",
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:  # noqa: S310
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                last_exc = exc
                if exc.code >= 500 and attempt < self.max_retries:
                    time.sleep(0.2 * (2**attempt))
                    continue
                raise
            except (TimeoutError, OSError) as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    time.sleep(0.2 * (2**attempt))
                    continue
                raise
        if last_exc:
            raise last_exc
        raise RuntimeError("Delhivery request failed.")

    def check_serviceability(self, pin_code: str) -> ServiceabilityResult:
        """Check if Delhivery services a given PIN code."""
        cleaned = pin_code.strip()
        if not re.match(r"^\d{6}$", cleaned):
            return ServiceabilityResult(serviceable=False, reason="PIN code must be 6 digits.")

        cache_key = f"delhivery:svc:{cleaned}"
        cached = cache.get(cache_key)
        if cached is not None:
            return ServiceabilityResult(**cached)

        try:
            data = self._request("GET", f"/pin-codes/json/?filter={cleaned}")
            # Delhivery returns serviceable PIN codes in the response
            if data.get("delivery_codes", []):
                days = 3 if cleaned.startswith(("11", "12", "40", "56")) else 5
                res = ServiceabilityResult(
                    serviceable=True, reason="Serviceable", estimated_days=days
                )
            else:
                res = ServiceabilityResult(
                    serviceable=False, reason=f"PIN code {cleaned} not serviceable."
                )
        except (TimeoutError, OSError, urllib.error.HTTPError):
            # Fallback to fake provider behavior
            res = ServiceabilityResult(serviceable=True, reason="Serviceable", estimated_days=5)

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
        """Get shipping rates for a PIN code and weight."""
        svc = self.check_serviceability(pin_code)
        if not svc.serviceable:
            return []

        # Delhivery standard rates
        base_rate = Decimal("70.00") if weight_grams <= 500 else Decimal("99.00")
        if weight_grams > 2000:
            base_rate = Decimal("149.00")

        return [
            ShippingRateQuote(
                carrier="Delhivery Standard",
                rate_inr=base_rate,
                estimated_days=svc.estimated_days,
            )
        ]

    def create_shipment(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        """Create a shipment with Delhivery. The request is not complete yet (L-56)."""
        data = self._request("POST", "/shipments/create/adhoc/", payload)
        return {
            "awb": self._waybill(data),
            "courier": "Delhivery",
            "label_url": str(data.get("label_url") or ""),
        }

    @staticmethod
    def _waybill(data: dict[str, Any]) -> str:
        if not data.get("waybill"):
            raise ShippingProviderError("Delhivery gave no tracking number.")
        return str(data["waybill"])

    def track(self, awb: str) -> list[dict[str, str]]:
        """Track shipment by AWB number."""
        data = self._request("GET", f"/shipments/tracking/?awb={awb}")
        return [
            {
                "status": str(item.get("status", "in_transit")).lower(),
                "location": str(item.get("location", "")),
                "awb": awb,
            }
            for item in data.get("data", [])
        ]

    def create_return(self, order_number: str, payload: dict[str, Any]) -> dict[str, str]:
        """Create a return shipment."""
        data = self._request("POST", "/shipments/create/return/", payload)
        return {"return_awb": self._waybill(data), "status": "pickup_scheduled"}


COURIER_SETTINGS = {
    "shiprocket": ("SHIPROCKET_EMAIL", "SHIPROCKET_PASSWORD", "SHIPROCKET_PICKUP_LOCATION"),
    "delhivery": ("DELHIVERY_API_KEY",),
}


def chosen_courier() -> str:
    return os.environ.get("DELIVERY_PROVIDER", "shiprocket").lower().strip()


def courier_problem() -> str:
    """Why the chosen courier cannot be used, for the start-up check and for staff."""
    chosen = chosen_courier()
    if chosen not in COURIER_SETTINGS:
        return f"No real courier is set up (DELIVERY_PROVIDER is '{chosen}')."
    missing = [n for n in COURIER_SETTINGS[chosen] if not os.environ.get(n, "").strip()]
    if missing:
        return f"The courier {chosen} is not set up. Missing: {', '.join(missing)}."
    return ""


def get_shipping_provider() -> ShippingProvider:
    """The courier in DELIVERY_PROVIDER. Without its login: the fake one in development and tests,
    and no shipping at all where REQUIRE_COURIER is set (production settings)."""
    provider = chosen_courier()
    problem = courier_problem()
    if problem and settings.REQUIRE_COURIER and not settings.ALLOW_FAKE_COURIER:
        return UnavailableShippingProvider(problem)

    if provider == "delhivery":
        api_key = os.environ.get("DELHIVERY_API_KEY", "").strip()
        if api_key:
            return DelhiveryShippingProvider(api_key=api_key)
    elif provider == "shiprocket":
        email = os.environ.get("SHIPROCKET_EMAIL", "").strip()
        password = os.environ.get("SHIPROCKET_PASSWORD", "").strip()
        if email and password:
            return ShiprocketShippingProvider(
                email=email,
                password=password,
                pickup_location=os.environ.get("SHIPROCKET_PICKUP_LOCATION", "").strip(),
            )

    # Fallback to fake provider for development/testing
    return FakeShippingProvider()
