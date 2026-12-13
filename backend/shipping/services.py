from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from audit.services import record_audit_event
from events.models import EventType
from events.services import emit
from integrations.shipping import ShippingProvider, get_shipping_provider
from manufacturing.services import assert_order_ready_to_ship
from orders.models import Order
from orders.services import transition
from shipping.models import Shipment, ShipmentItem, TrackingEvent

COURIER_TO_ORDER_STATUS: dict[str, str] = {
    "picked_up": Order.STATUS_SHIPPED,
    "in_transit": Order.STATUS_SHIPPED,
    "out_for_delivery": Order.STATUS_SHIPPED,
    "delivered": Order.STATUS_DELIVERED,
}


def _shipment_payload(shipment: Shipment) -> dict[str, Any]:
    return {
        "order_id": shipment.order_id,
        "courier": shipment.courier,
        "awb_number": shipment.awb_number,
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
    weight_grams: int = 1000,
    dimensions_cm: str = "20x20x20",
    courier: str = "",
    actor: Any = None,
    provider: ShippingProvider | None = None,
) -> Shipment:
    """Create or retry a shipment for a paid/processing order without duplicating."""
    with transaction.atomic():
        order = Order.objects.prefetch_related("lines").select_for_update().get(pk=order_id)
        if order.status not in (
            Order.STATUS_PAID,
            Order.STATUS_PROCESSING,
            Order.STATUS_SHIPPED,
        ):
            raise ValidationError("Order must be paid or processing before creating shipment.")

        assert_order_ready_to_ship(order_id=order.pk)

        shipment, _ = Shipment.objects.select_for_update().get_or_create(
            order_id=order.pk,
            defaults={
                "warehouse_id": warehouse_id,
                "weight_grams": weight_grams,
                "dimensions_cm": dimensions_cm,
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

        if not shipment.items.exists():
            for line in order.lines.all():
                ShipmentItem.objects.create(
                    shipment=shipment, order_line_id=line.pk, quantity=line.quantity
                )

    prov = provider or get_shipping_provider()
    try:
        result = prov.create_shipment(
            order.order_number,
            {
                "order_number": order.order_number,
                "warehouse_id": warehouse_id,
                "weight_grams": weight_grams,
                "dimensions_cm": dimensions_cm,
                "courier": courier,
            },
        )
    except Exception as exc:
        shipment.status = Shipment.STATUS_FAILED
        shipment.last_error = str(exc)[:255]
        shipment.save(update_fields=["status", "last_error", "updated_at"])
        raise ValidationError(f"Shipment provider error: {exc}") from exc

    with transaction.atomic():
        shipment = Shipment.objects.select_for_update().get(pk=shipment.pk)
        shipment.awb_number = result["awb"]
        shipment.courier = result.get("courier", courier)
        shipment.label_url = result.get("label_url", "")
        shipment.status = Shipment.STATUS_CREATED
        shipment.last_error = ""
        shipment.save()

        order = Order.objects.select_for_update().get(pk=order_id)
        if order.status == Order.STATUS_PAID:
            order = transition(
                order.pk, Order.STATUS_PROCESSING, actor=actor, reason="Shipment preparing"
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
) -> tuple[TrackingEvent | None, bool]:
    """Idempotently record a tracking event and map courier status to Order status."""
    shipment = Shipment.objects.filter(awb_number=awb_number).first()
    if shipment is None:
        raise ValidationError(f"Unknown AWB number: {awb_number}")

    normalized = courier_status.strip().lower().replace(" ", "_")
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
            # Courier updates can arrive late or twice: delivered stays delivered.
            shipment = Shipment.objects.select_for_update().get(pk=shipment.pk)
            if shipment.status != Shipment.STATUS_DELIVERED:
                if normalized == "delivered":
                    mark_shipment_delivered(shipment)
                elif normalized in ("picked_up", "in_transit", "out_for_delivery"):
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
            return event, True
    except IntegrityError:
        return None, False


def poll_active_shipments(*, provider: ShippingProvider | None = None) -> int:
    """Fallback polling task for active shipments."""
    prov = provider or get_shipping_provider()
    active = list(
        Shipment.objects.filter(
            status__in=[Shipment.STATUS_CREATED, Shipment.STATUS_IN_TRANSIT]
        ).exclude(awb_number__isnull=True)
    )
    recorded = 0
    for ship in active:
        if not ship.awb_number:
            continue
        events = prov.track(ship.awb_number)
        for idx, ev in enumerate(events):
            c_status = str(ev.get("status", "in_transit"))
            loc = str(ev.get("location", ""))
            key = f"poll:{ship.awb_number}:{c_status}:{loc}:{idx}"
            _, created = record_tracking_event(
                awb_number=ship.awb_number,
                courier_status=c_status,
                event_key=key,
                location=loc,
            )
            if created:
                recorded += 1
    return recorded


def get_order_tracking(order_id: int) -> dict[str, Any] | None:
    shipment = (
        Shipment.objects.prefetch_related("tracking_events").filter(order_id=order_id).first()
    )
    if shipment is None:
        return None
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
