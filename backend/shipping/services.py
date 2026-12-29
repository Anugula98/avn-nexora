from __future__ import annotations

import logging
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from audit.services import record_audit_event
from b2b.services import is_credit_order
from common import alarms
from events.models import EventType
from events.services import emit
from integrations.shipping import (
    COURIERS,
    ServiceabilityResult,
    ShippingProvider,
    ShippingProviderError,
    ShippingRateQuote,
    box_size,
    delivery_price_for_weight,
    get_shipping_provider,
)
from manufacturing.services import assert_order_ready_to_ship
from orders.models import Order, OrderLine
from orders.services import transition
from shipping.areas import delivery_area_problem
from shipping.models import Shipment, ShipmentItem, TrackingEvent

logger = logging.getLogger(__name__)

DEFAULT_WEIGHT_GRAMS = 1000
DEFAULT_BOX_CM = "20x20x20"
SUNDAY = 6
#: A courier that let a customer wait this long and then failed is not asked for a while.
COURIER_SLOW_SECONDS = 2
COURIER_PAUSE_SECONDS = 60

COURIER_TO_ORDER_STATUS: dict[str, str] = {
    "picked_up": Order.STATUS_SHIPPED,
    "in_transit": Order.STATUS_SHIPPED,
    "out_for_delivery": Order.STATUS_SHIPPED,
    "undelivered": Order.STATUS_SHIPPED,
    "delivered": Order.STATUS_DELIVERED,
}


def _shipment_payload(shipment: Shipment) -> dict[str, Any]:
    return {
        "order_id": shipment.order_id,
        "courier": shipment.courier,
        "awb_number": shipment.awb_number,
    }


def catalogue_weight_grams(parcel: list[tuple[OrderLine, int]]) -> int | None:
    """Weight of these (line, quantity) pairs, or None when the catalogue lacks one."""
    total = 0
    for line, quantity in parcel:
        weight = line.variant.shipping_weight_grams if line.variant else None
        if not weight:
            return None
        total += weight * quantity
    return total or None


def catalogue_box_cm(parcel: list[tuple[OrderLine, int]]) -> str:
    """The boxes of these (line, quantity) pairs stacked flat, or "" when the catalogue lacks one.

    An estimate for the courier: staff who pack in another box enter its size. Printed products
    have the size of the item in the catalogue, not of its box, so they count as lacking one.
    """
    length = breadth = height = 0.0
    for line, quantity in parcel:
        variant = line.variant
        if variant is None or variant.product.made_to_order:
            return ""
        try:
            low, middle, high = sorted(
                box_size(variant.dimensions_cm or variant.product.dimensions_cm)
            )
        except ShippingProviderError:  # empty, or not three sizes
            return ""
        length, breadth = max(length, high), max(breadth, middle)
        height += low * quantity
    return f"{length:g}x{breadth:g}x{height:g}" if parcel else ""


def parcel_for(order: Order) -> tuple[int | None, str]:
    """Weight and box size known for this order's parcel: None or "" is for staff to fill in.

    A shipment that the courier refused keeps what was entered for it.
    """
    earlier = Shipment.objects.filter(order_id=order.pk).first()
    if earlier is not None:
        return earlier.weight_grams, earlier.dimensions_cm
    lines = order.lines.select_related("variant__product")
    parcel = [(line, line.quantity) for line in lines]
    return catalogue_weight_grams(parcel), catalogue_box_cm(parcel)


def courier_payload(
    order: Order, parcel: list[tuple[OrderLine, int]], *, weight_grams: int, dimensions_cm: str
) -> dict[str, Any]:
    """What a courier needs to know about a parcel with these (line, quantity) pairs."""
    address = getattr(order, "shipping_address", None)
    items: list[dict[str, Any]] = [
        {
            "sku": line.sku,
            "name": line.name,
            "quantity": quantity,
            "hsn_code": line.hsn_code,
            "price_with_tax_inr": (line.unit_price_inr * (1 + line.gst_rate / 100)).quantize(
                Decimal("0.01")
            ),
        }
        for line, quantity in parcel
    ]
    return {
        "order_number": order.order_number,
        "order_date": order.created_at,
        "customer_email": order.customer_email,
        "address": {
            "recipient_name": address.recipient_name,
            "phone": address.phone,
            "line1": address.line1,
            "line2": address.line2,
            "city": address.city,
            "state": address.state,
            "pin_code": address.pin_code,
        }
        if address
        else None,
        "seller": {
            "name": order.seller.company_name,
            "gstin": order.seller.gstin,
        },
        "items": items,
        "total_inr": sum(
            (i["price_with_tax_inr"] * i["quantity"] for i in items), Decimal("0.00")
        ),
        "weight_grams": weight_grams,
        "dimensions_cm": dimensions_cm,
    }


def mark_shipment_delivered(shipment: Shipment, *, actor: Any = None) -> None:
    """For a locked shipment that is not delivered yet."""
    shipment.status = Shipment.STATUS_DELIVERED
    shipment.save(update_fields=["status", "updated_at"])
    emit(EventType.SHIPMENT_DELIVERED, shipment, _shipment_payload(shipment), actor=actor)


def create_shipment_for_order(
    *,
    order_id: int,
    warehouse_id: int = 1,
    weight_grams: int | None = None,
    dimensions_cm: str = "",
    courier: str = "",
    actor: Any = None,
    provider: ShippingProvider | None = None,
) -> Shipment:
    """Create or retry a shipment for a paid/processing order without duplicating.

    A company order on credit is shipped before it is paid.

    Without a weight or box size, the catalogue's are used, else 1 kg and 20x20x20 cm. A courier
    that gives no tracking number raises, and the order is not marked shipped. ``last_error`` on a
    created shipment is something staff still have to do, such as booking the pickup.
    """
    with transaction.atomic():
        order = (
            Order.objects.prefetch_related("lines__variant__product")
            .select_for_update()
            .get(pk=order_id)
        )
        on_credit = order.status == Order.STATUS_PENDING_PAYMENT and is_credit_order(order.pk)
        if not on_credit and order.status not in (
            Order.STATUS_PAID,
            Order.STATUS_PROCESSING,
            Order.STATUS_SHIPPED,
        ):
            raise ValidationError("Order must be paid or processing before creating shipment.")

        assert_order_ready_to_ship(order_id=order.pk)

        parcel = [(line, line.quantity) for line in order.lines.all()]
        shipment, new = Shipment.objects.select_for_update().get_or_create(
            order_id=order.pk,
            defaults={
                "warehouse_id": warehouse_id,
                "weight_grams": weight_grams
                or catalogue_weight_grams(parcel)
                or DEFAULT_WEIGHT_GRAMS,
                "dimensions_cm": dimensions_cm or catalogue_box_cm(parcel) or DEFAULT_BOX_CM,
                "courier": courier,
                "status": Shipment.STATUS_PENDING,
            },
        )
        if shipment.status in (
            Shipment.STATUS_CREATED,
            Shipment.STATUS_IN_TRANSIT,
            Shipment.STATUS_DELIVERED,
        ):
            return shipment
        if not new and (weight_grams or dimensions_cm):  # a retry may correct the parcel
            shipment.weight_grams = weight_grams or shipment.weight_grams
            shipment.dimensions_cm = dimensions_cm or shipment.dimensions_cm
            shipment.save(update_fields=["weight_grams", "dimensions_cm", "updated_at"])

        if not shipment.items.exists():
            for line, quantity in parcel:
                ShipmentItem.objects.create(
                    shipment=shipment, order_line_id=line.pk, quantity=quantity
                )

    prov = provider or get_shipping_provider()
    try:
        result = prov.create_shipment(
            order.order_number,
            {
                **courier_payload(
                    order,
                    parcel,
                    weight_grams=shipment.weight_grams,
                    dimensions_cm=shipment.dimensions_cm,
                ),
                "total_inr": order.total_inr,  # after discounts, with shipping
                "warehouse_id": warehouse_id,
                "courier": courier,
            },
        )
    except Exception as exc:
        # Not when a second click got its tracking number in the meantime.
        Shipment.objects.filter(
            pk=shipment.pk, status__in=[Shipment.STATUS_PENDING, Shipment.STATUS_FAILED]
        ).update(
            status=Shipment.STATUS_FAILED, last_error=str(exc)[:255], updated_at=timezone.now()
        )
        raise ValidationError(f"Shipment provider error: {exc}") from exc

    from notifications.events import SHIPS_AT_ONCE

    with transaction.atomic():
        shipment = Shipment.objects.select_for_update().get(pk=shipment.pk)
        if shipment.status not in (Shipment.STATUS_PENDING, Shipment.STATUS_FAILED):
            return shipment  # a second click finished first
        shipment.awb_number = result["awb"]
        shipment.courier = result.get("courier", courier)
        shipment.courier_service = prov.code
        shipment.label_url = result.get("label_url", "")
        shipment.status = Shipment.STATUS_CREATED
        shipment.last_error = result.get("warning", "")[:255]
        shipment.save()

        order = Order.objects.select_for_update().get(pk=order_id)
        if order.status in (Order.STATUS_PAID, Order.STATUS_PENDING_PAYMENT):
            order = transition(
                order.pk, Order.STATUS_PROCESSING, actor=actor, reason=SHIPS_AT_ONCE
            )
        if order.status == Order.STATUS_PROCESSING:
            transition(
                order.pk,
                Order.STATUS_SHIPPED,
                actor=actor,
                reason=f"Shipped via {shipment.courier} ({shipment.awb_number})",
            )

        record_audit_event(
            action="create",
            model_name="shipping.Shipment",
            object_id=str(shipment.pk),
            actor=actor,
            new_values={"awb": shipment.awb_number, "courier": shipment.courier},
        )
        emit(EventType.SHIPMENT_CREATED, shipment, _shipment_payload(shipment), actor=actor)
    return shipment


def record_tracking_event(
    *,
    awb_number: str,
    courier_status: str,
    event_key: str,
    location: str = "",
    description: str = "",
    occurred_at: datetime | None = None,
) -> tuple[TrackingEvent | None, bool]:
    """Idempotently record a tracking event and map courier status to Order status."""
    shipment = Shipment.objects.filter(awb_number=awb_number).first()
    if shipment is None:
        raise ValidationError(f"Unknown AWB number: {awb_number}")

    normalized = courier_status.strip().lower().replace(" ", "_")
    if normalized.startswith("undelivered"):  # Shiprocket: "undelivered-1st attempt" and others
        normalized = "undelivered"
    mapped = COURIER_TO_ORDER_STATUS.get(normalized, "")

    try:
        with transaction.atomic():
            event = TrackingEvent.objects.create(
                shipment=shipment,
                event_key=event_key,
                courier_status=normalized,
                mapped_order_status=mapped,
                location=location,
                description=description,
            )
            if occurred_at is not None:
                TrackingEvent.objects.filter(pk=event.pk).update(occurred_at=occurred_at)
                event.occurred_at = occurred_at
            # Courier updates can arrive late or twice: delivered stays delivered.
            shipment = Shipment.objects.select_for_update().get(pk=shipment.pk)
            if shipment.status != Shipment.STATUS_DELIVERED:
                if normalized == "delivered":
                    mark_shipment_delivered(shipment)
                elif normalized in ("picked_up", "in_transit", "out_for_delivery", "undelivered"):
                    shipment.status = Shipment.STATUS_IN_TRANSIT
                    shipment.save(update_fields=["status", "updated_at"])

            if mapped:
                order = Order.objects.select_for_update().get(pk=shipment.order_id)
                if order.status != mapped:
                    try:
                        transition(
                            order.pk,
                            mapped,
                            reason=f"Courier tracking: {normalized} ({location})",
                        )
                    except ValidationError:
                        pass
                if normalized == "out_for_delivery":
                    from notifications.events import notify_out_for_delivery

                    order.refresh_from_db(fields=["status"])
                    notify_out_for_delivery(order, event.occurred_at)
                elif normalized == "undelivered":
                    from notifications.events import notify_failed_delivery

                    order.refresh_from_db(fields=["status"])
                    notify_failed_delivery(order, event.occurred_at, description)
            return event, True
    except IntegrityError:
        return None, False


def get_courier_delivered_at(order_id: int) -> datetime | None:
    """When the courier says it delivered the order's parcel, or None."""
    return (
        TrackingEvent.objects.filter(shipment__order_id=order_id, courier_status="delivered")
        .order_by("occurred_at", "id")
        .values_list("occurred_at", flat=True)
        .first()
    )


def _courier_of(shipment: Shipment, known: dict[str, ShippingProvider]) -> ShippingProvider:
    """The courier that has this parcel, whatever the flags say now."""
    name = shipment.courier_service
    if name not in known:
        known[name] = get_shipping_provider(name if name in COURIERS else None)
    return known[name]


def _parse_event_time(raw: Any) -> datetime | None:
    if not raw:
        return None
    parsed = parse_datetime(str(raw).strip())
    if parsed is not None and timezone.is_naive(parsed):
        return timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _parse_edd(raw: Any) -> date | None:
    text = str(raw or "").strip()[:10]
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def sync_shipment_tracking(
    shipment: Shipment,
    *,
    provider: ShippingProvider | None = None,
    couriers: dict[str, ShippingProvider] | None = None,
) -> int:
    """Fetch live tracking from the shipment's courier and persist events + expected delivery."""
    if not shipment.awb_number:
        return 0
    known = couriers if couriers is not None else {}
    prov = provider or _courier_of(shipment, known)
    details = prov.track_details(shipment.awb_number)
    events = details.get("events") or []
    edd = _parse_edd(details.get("expected_delivery_date"))
    if edd is not None:
        Order.objects.filter(pk=shipment.order_id).exclude(expected_delivery_date=edd).update(
            expected_delivery_date=edd, updated_at=timezone.now()
        )
    recorded = 0
    for idx, ev in enumerate(events):
        c_status = str(ev.get("status", "in_transit"))
        loc = str(ev.get("location", ""))
        desc = str(ev.get("description", ""))[:255]
        occurred_at = _parse_event_time(ev.get("occurred_at"))
        key = f"poll:{shipment.awb_number}:{c_status}:{loc}:{idx}"
        _, created = record_tracking_event(
            awb_number=shipment.awb_number,
            courier_status=c_status,
            event_key=key,
            location=loc,
            description=desc,
            occurred_at=occurred_at,
        )
        if created:
            recorded += 1
    return recorded


def poll_active_shipments(*, provider: ShippingProvider | None = None) -> int:
    """Fallback polling task for active shipments.

    One unreadable shipment does not stop the others; when none could be read, the task fails.
    """
    couriers: dict[str, ShippingProvider] = {}
    active = list(
        Shipment.objects.filter(
            status__in=[Shipment.STATUS_CREATED, Shipment.STATUS_IN_TRANSIT]
        ).exclude(awb_number__isnull=True)
    )
    recorded = 0
    read = 0
    last_error: OSError | None = None
    for ship in active:
        if not ship.awb_number:
            continue
        try:
            recorded += sync_shipment_tracking(ship, provider=provider, couriers=couriers)
        except OSError as exc:
            logger.warning("Could not read tracking of shipment %s: %s", ship.pk, exc)
            last_error = exc
            continue
        read += 1
    if last_error is not None and not read:
        raise last_error
    return recorded


def order_lead_time_days(order: Order) -> int:
    """Business days until the slowest product of an order can be sent; 0 once it has left."""
    if order.status == Order.STATUS_SHIPPED:
        return 0
    slowest = order.lines.aggregate(days=Max("variant__product__lead_time_days"))["days"]
    return int(slowest or 0)


def days_until_sent(business_days: int, start: date | None = None) -> int:
    """Calendar days in which that many business days pass. The shop works Monday to Saturday."""
    first = start or timezone.localdate()
    day = first
    left = max(0, business_days)
    while left:
        day += timedelta(days=1)
        if day.weekday() != SUNDAY:
            left -= 1
    return (day - first).days


def ask_courier(
    provider: ShippingProvider, pin_code: str, *, weight_grams: int
) -> tuple[ServiceabilityResult, list[ShippingRateQuote]]:
    """Whether the courier goes there and for how much, while a customer waits.

    Raises OSError when it does not answer. The server handles only a few requests at a time, so
    customers who all wait for a silent courier would stop the shop for everyone: after a slow
    failure the courier is left alone for a minute.
    """
    silent = f"courier:silent:{provider.code}"
    if cache.get(silent):
        raise ShippingProviderError("The courier did not answer a moment ago.")
    provider.hurry()
    started = time.monotonic()
    try:
        service = provider.check_serviceability(pin_code)
        rates = provider.get_rates(pin_code, weight_grams) if service.serviceable else []
    except OSError:  # also timeouts and refusals
        if time.monotonic() - started >= COURIER_SLOW_SECONDS:
            cache.set(silent, True, timeout=COURIER_PAUSE_SECONDS)
            alarms.report(
                "The courier does not answer: customers pay our own delivery price",
                every_seconds=alarms.HOUR,
            )
        raise
    return service, rates


def price_without_courier(weight_grams: int) -> Decimal:
    """Our own price for the weight, never less than the flat charge."""
    return max(Decimal("149.00"), delivery_price_for_weight(weight_grams))


def estimate_delivery_for_pin(
    pin_code: str,
    *,
    weight_grams: int = DEFAULT_WEIGHT_GRAMS,
    lead_time_days: int = 0,
    provider: ShippingProvider | None = None,
) -> dict[str, Any]:
    """Return serviceability, shipping rate, and expected delivery date for a PIN code."""
    cleaned = pin_code.strip()
    if problem := delivery_area_problem(cleaned):
        return {
            "pin_code": cleaned,
            "serviceable": False,
            "reason": problem,
            "estimated_days": None,
            "expected_delivery_date": None,
            "shipping_inr": None,
            "carrier": "",
        }
    prov = provider or get_shipping_provider()
    try:
        svc, rates = ask_courier(prov, cleaned, weight_grams=max(1, weight_grams))
        if not svc.serviceable:
            return {
                "pin_code": cleaned,
                "serviceable": False,
                "reason": svc.reason,
                "estimated_days": None,
                "expected_delivery_date": None,
                "shipping_inr": None,
                "carrier": "",
            }
        shipping_inr = rates[0].rate_inr if rates else Decimal("0.00")
        transit_days = rates[0].estimated_days if rates else svc.estimated_days
        carrier = rates[0].carrier if rates else ""
        reason = svc.reason
    except OSError:
        shipping_inr = price_without_courier(weight_grams)
        transit_days = 5
        carrier = "Standard"
        reason = "Estimated standard delivery"

    total_days = max(1, transit_days + days_until_sent(min(lead_time_days, 365)))
    return {
        "pin_code": cleaned,
        "serviceable": True,
        "reason": reason,
        "estimated_days": total_days,
        "expected_delivery_date": timezone.localdate() + timedelta(days=total_days),
        "shipping_inr": shipping_inr,
        "carrier": carrier,
    }


def get_order_tracking(order_id: int, *, live: bool = False) -> dict[str, Any] | None:
    shipment = (
        Shipment.objects.prefetch_related("tracking_events").filter(order_id=order_id).first()
    )
    if shipment is None:
        return None
    if (
        live
        and shipment.awb_number
        and shipment.status in (Shipment.STATUS_CREATED, Shipment.STATUS_IN_TRANSIT)
    ):
        cache_key = f"tracking:live:{shipment.pk}"
        if not cache.get(cache_key):
            cache.set(cache_key, 1, timeout=30)
            try:
                sync_shipment_tracking(shipment)
            except (OSError, ShippingProviderError) as exc:
                logger.warning("Live tracking refresh failed for shipment %s: %s", shipment.pk, exc)
            shipment = (
                Shipment.objects.prefetch_related("tracking_events")
                .filter(pk=shipment.pk)
                .first()
                or shipment
            )
    return {
        "awb_number": shipment.awb_number,
        "courier": shipment.courier,
        "status": shipment.status,
        "events": [
            {
                "courier_status": e.courier_status,
                "location": e.location,
                "description": e.description,
                "occurred_at": e.occurred_at.isoformat(),
            }
            for e in shipment.tracking_events.all()
        ],
    }
