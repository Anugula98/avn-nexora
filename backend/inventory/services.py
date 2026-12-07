from __future__ import annotations

import threading
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import connection, transaction
from django.db.models import F, Sum
from django.utils import timezone

from accounts.services import get_role_emails
from audit.services import record_audit_event
from common.services import is_enabled as is_flag_enabled
from inventory.models import StockLevel, StockMovement, StockReservation, Warehouse

_sqlite_locks_guard = threading.Lock()
_sqlite_variant_locks: dict[int, threading.Lock] = {}


def _get_variant_lock(variant_id: int) -> threading.Lock:
    with _sqlite_locks_guard:
        if variant_id not in _sqlite_variant_locks:
            _sqlite_variant_locks[variant_id] = threading.Lock()
        return _sqlite_variant_locks[variant_id]


def get_stock_status_map(variant_ids: list[int]) -> dict[int, dict[str, Any]]:
    """Batch-fetch real stock availability for a list of variant IDs (1 query)."""
    if not variant_ids:
        return {}
    show_low_stock = is_flag_enabled("show_low_stock_count")
    rows = (
        StockLevel.objects.filter(variant_id__in=variant_ids, warehouse__is_active=True)
        .values("variant_id")
        .annotate(
            on_hand=Sum("quantity_on_hand"),
            reserved=Sum("quantity_reserved"),
            threshold=Sum("reorder_threshold"),
        )
    )
    result: dict[int, dict[str, Any]] = {}
    for row in rows:
        vid = int(row["variant_id"])
        avail = max(0, int(row["on_hand"] or 0) - int(row["reserved"] or 0))
        threshold = int(row["threshold"] or 0)
        low_count = avail if (show_low_stock and 0 < avail <= threshold) else None
        result[vid] = {
            "status": "in_stock" if avail > 0 else "out_of_stock",
            "available": avail,
            "low_stock_count": low_count,
        }
    return result


def get_in_stock_variant_ids() -> list[int]:
    """Return IDs of variants with positive available stock."""
    rows = (
        StockLevel.objects.filter(warehouse__is_active=True)
        .values("variant_id")
        .annotate(on_hand=Sum("quantity_on_hand"), reserved=Sum("quantity_reserved"))
    )
    return [
        int(r["variant_id"]) for r in rows if (int(r["on_hand"] or 0) - int(r["reserved"] or 0)) > 0
    ]


def reserve_stock(
    *,
    variant_id: int,
    owner_key: str,
    quantity: int,
    ttl_minutes: int = 15,
) -> StockReservation:
    """Atomically reserve stock for a cart/buyer using row-level locking."""
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than zero.")

    def _do_reserve() -> StockReservation:
        with transaction.atomic():
            now = timezone.now()
            expires_at = now + timedelta(minutes=ttl_minutes)

            # Release any existing active reservation for this owner + variant first
            existing_qs = StockReservation.objects.select_for_update().filter(
                variant_id=variant_id,
                owner_key=owner_key,
                status=StockReservation.STATUS_ACTIVE,
            )
            for old_res in existing_qs:
                StockLevel.objects.filter(
                    variant_id=variant_id, warehouse=old_res.warehouse
                ).update(quantity_reserved=F("quantity_reserved") - old_res.quantity)
                old_res.status = StockReservation.STATUS_RELEASED
                old_res.save(update_fields=["status"])

            levels = list(
                StockLevel.objects.select_for_update()
                .filter(variant_id=variant_id, warehouse__is_active=True)
                .order_by("-quantity_on_hand")
            )
            chosen = next((lvl for lvl in levels if lvl.available_quantity >= quantity), None)
            if chosen is None:
                raise ValidationError("Insufficient stock available.")

            chosen.quantity_reserved += quantity
            chosen.save(update_fields=["quantity_reserved", "updated_at"])

            reservation = StockReservation.objects.create(
                variant_id=variant_id,
                warehouse=chosen.warehouse,
                owner_key=owner_key,
                quantity=quantity,
                expires_at=expires_at,
                status=StockReservation.STATUS_ACTIVE,
            )
            StockMovement.objects.create(
                variant_id=variant_id,
                warehouse=chosen.warehouse,
                movement_type=StockMovement.TYPE_RESERVE,
                quantity_delta=-quantity,
                reason="Cart reservation",
                reference_id=owner_key,
            )
            return reservation

    if connection.vendor == "sqlite":
        with _get_variant_lock(variant_id):
            return _do_reserve()
    return _do_reserve()


@transaction.atomic
def release_reservation(*, owner_key: str, variant_id: int | None = None) -> int:
    """Release active reservations for an owner key."""
    qs = StockReservation.objects.select_for_update().filter(
        owner_key=owner_key, status=StockReservation.STATUS_ACTIVE
    )
    if variant_id is not None:
        qs = qs.filter(variant_id=variant_id)

    released = 0
    for res in qs:
        level = StockLevel.objects.select_for_update().get(
            variant_id=res.variant_id, warehouse=res.warehouse
        )
        level.quantity_reserved = max(0, level.quantity_reserved - res.quantity)
        level.save(update_fields=["quantity_reserved", "updated_at"])
        res.status = StockReservation.STATUS_RELEASED
        res.save(update_fields=["status"])
        StockMovement.objects.create(
            variant_id=res.variant_id,
            warehouse=res.warehouse,
            movement_type=StockMovement.TYPE_RELEASE,
            quantity_delta=res.quantity,
            reason="Cart reservation released",
            reference_id=owner_key,
        )
        released += 1
    return released


@transaction.atomic
def release_expired_reservations() -> int:
    """Release all expired active stock reservations and check low-stock thresholds."""
    now = timezone.now()
    expired = list(
        StockReservation.objects.select_for_update().filter(
            status=StockReservation.STATUS_ACTIVE, expires_at__lte=now
        )
    )
    count = 0
    for res in expired:
        level = StockLevel.objects.select_for_update().get(
            variant_id=res.variant_id, warehouse=res.warehouse
        )
        level.quantity_reserved = max(0, level.quantity_reserved - res.quantity)
        level.save(update_fields=["quantity_reserved", "updated_at"])
        res.status = StockReservation.STATUS_RELEASED
        res.save(update_fields=["status"])
        StockMovement.objects.create(
            variant_id=res.variant_id,
            warehouse=res.warehouse,
            movement_type=StockMovement.TYPE_RELEASE,
            quantity_delta=res.quantity,
            reason="Expired reservation released",
            reference_id=res.owner_key,
        )
        count += 1

    check_low_stock_alerts()
    return count


def check_low_stock_alerts() -> int:
    """Notify Inventory Managers when any StockLevel drops to or below reorder_threshold."""
    low_levels = [
        lvl
        for lvl in StockLevel.objects.select_related("warehouse").all()
        if lvl.available_quantity <= lvl.reorder_threshold
    ]
    if not low_levels:
        return 0

    recipients = get_role_emails("Inventory Manager")
    if recipients:
        lines = [
            f"- variant_id={lvl.variant_id} @ {lvl.warehouse.code}: "
            f"available={lvl.available_quantity} (threshold={lvl.reorder_threshold})"
            for lvl in low_levels
        ]
        send_mail(
            subject="AVN Nexora Low Stock Alert",
            message="The following variants are at or below reorder threshold:\n\n"
            + "\n".join(lines),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
            fail_silently=True,
        )
    return len(low_levels)


@transaction.atomic
def adjust_stock(
    *,
    variant_id: int,
    warehouse: Warehouse,
    quantity_delta: int,
    reorder_threshold: int | None = None,
    reason: str = "Manual stock adjustment",
    actor: Any = None,
) -> StockLevel:
    """Adjust stock on hand and write StockMovement + AuditLog."""
    level, _ = StockLevel.objects.select_for_update().get_or_create(
        variant_id=variant_id,
        warehouse=warehouse,
        defaults={"quantity_on_hand": 0, "quantity_reserved": 0},
    )
    old_qty = level.quantity_on_hand
    new_qty = old_qty + quantity_delta
    if new_qty < level.quantity_reserved:
        raise ValidationError("Stock on hand cannot drop below reserved quantity.")
    level.quantity_on_hand = new_qty
    if reorder_threshold is not None:
        level.reorder_threshold = reorder_threshold
    level.save()

    StockMovement.objects.create(
        variant_id=variant_id,
        warehouse=warehouse,
        movement_type=(
            StockMovement.TYPE_RESTOCK if quantity_delta > 0 else StockMovement.TYPE_ADJUSTMENT
        ),
        quantity_delta=quantity_delta,
        reason=reason,
    )
    if actor is not None:
        record_audit_event(
            action="update",
            model_name="inventory.StockLevel",
            object_id=str(level.pk),
            actor=actor,
            old_values={"quantity_on_hand": old_qty},
            new_values={"quantity_on_hand": new_qty, "reason": reason},
        )
    return level


def list_active_warehouses() -> list[tuple[int, str, str]]:
    """Return (id, code, name) tuples for active warehouses."""
    return [
        (w.pk, w.code, w.name)
        for w in Warehouse.objects.filter(is_active=True).order_by("code")
    ]


def adjust_stock_by_warehouse_id(
    *,
    variant_id: int,
    warehouse_id: int,
    quantity_delta: int,
    reason: str = "Manual stock adjustment",
    actor: Any = None,
) -> StockLevel:
    """Adjust stock using warehouse_id without requiring cross-app Warehouse model import."""
    warehouse = Warehouse.objects.get(pk=warehouse_id)
    return adjust_stock(
        variant_id=variant_id,
        warehouse=warehouse,
        quantity_delta=quantity_delta,
        reason=reason,
        actor=actor,
    )


@transaction.atomic
def consume_spool_from_inventory(
    *,
    variant_id: int,
    warehouse_id: int,
    reason: str,
    actor: Any = None,
) -> int:
    """Deduct 1 spool unit from Phase 1 inventory and return the StockMovement ID."""
    warehouse = Warehouse.objects.get(pk=warehouse_id)
    adjust_stock(
        variant_id=variant_id,
        warehouse=warehouse,
        quantity_delta=-1,
        reason=reason,
        actor=actor,
    )
    movement = (
        StockMovement.objects.filter(variant_id=variant_id, warehouse=warehouse)
        .order_by("-id")
        .first()
    )
    return int(movement.pk) if movement is not None else 0


@transaction.atomic
def commit_reservation(
    *,
    owner_key: str,
    variant_id: int,
    quantity: int,
    reference_id: str,
) -> int:
    """Convert an active stock reservation into a committed sale movement."""
    res = (
        StockReservation.objects.select_for_update()
        .filter(
            owner_key=owner_key,
            variant_id=variant_id,
            status=StockReservation.STATUS_ACTIVE,
        )
        .first()
    )
    if res is not None:
        if res.quantity < quantity:
            raise ValidationError("Reserved quantity is less than requested order quantity.")
        level = StockLevel.objects.select_for_update().get(
            variant_id=variant_id, warehouse=res.warehouse
        )
        if level.quantity_on_hand < quantity:
            raise ValidationError("Insufficient stock on hand.")
        level.quantity_on_hand -= quantity
        level.quantity_reserved = max(0, level.quantity_reserved - res.quantity)
        level.save(update_fields=["quantity_on_hand", "quantity_reserved", "updated_at"])
        res.status = StockReservation.STATUS_CONSUMED
        res.save(update_fields=["status"])
        warehouse = res.warehouse
    else:
        levels = list(
            StockLevel.objects.select_for_update()
            .filter(variant_id=variant_id, warehouse__is_active=True)
            .order_by("-quantity_on_hand")
        )
        chosen = next((lvl for lvl in levels if lvl.available_quantity >= quantity), None)
        if chosen is None:
            raise ValidationError("Insufficient stock available to commit order.")
        chosen.quantity_on_hand -= quantity
        chosen.save(update_fields=["quantity_on_hand", "updated_at"])
        warehouse = chosen.warehouse

    StockMovement.objects.create(
        variant_id=variant_id,
        warehouse=warehouse,
        movement_type=StockMovement.TYPE_SALE,
        quantity_delta=-quantity,
        reason="Order placed",
        reference_id=reference_id,
    )
    return int(warehouse.pk)


@transaction.atomic
def restore_committed_stock(
    *,
    variant_id: int,
    quantity: int,
    reference_id: str,
) -> None:
    """Restore committed stock when an order is cancelled before shipment."""
    sale_movement = (
        StockMovement.objects.filter(
            variant_id=variant_id,
            movement_type=StockMovement.TYPE_SALE,
            reference_id=reference_id,
        )
        .select_related("warehouse")
        .first()
    )
    if sale_movement is not None:
        warehouse = sale_movement.warehouse
    else:
        existing_level = (
            StockLevel.objects.filter(variant_id=variant_id, warehouse__is_active=True)
            .select_related("warehouse")
            .first()
        )
        if existing_level is not None:
            warehouse = existing_level.warehouse
        else:
            warehouse_fallback = Warehouse.objects.filter(is_active=True).first()
            if warehouse_fallback is None:
                return
            warehouse = warehouse_fallback

    level, _ = StockLevel.objects.select_for_update().get_or_create(
        variant_id=variant_id,
        warehouse=warehouse,
        defaults={"quantity_on_hand": 0, "quantity_reserved": 0},
    )
    level.quantity_on_hand += quantity
    level.save(update_fields=["quantity_on_hand", "updated_at"])
    StockMovement.objects.create(
        variant_id=variant_id,
        warehouse=warehouse,
        movement_type=StockMovement.TYPE_RESTOCK,
        quantity_delta=quantity,
        reason="Order cancelled before shipment",
        reference_id=reference_id,
    )
