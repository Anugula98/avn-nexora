"""Stock services used by cart, checkout, orders, returns, admin and manufacturing.

Single source of truth (F1 schema hardening): every function here reads and writes
``InventoryLevel`` (quantities), ``InventoryReservation`` (cart holds) and
``InventoryMovement`` (immutable ledger). The legacy ``StockLevel`` / ``StockMovement`` /
``StockReservation`` tables are frozen and no longer read or written.

Available-to-sell for a row is
    on_hand - reserved - allocated - damaged - quarantine   (floored at 0)
and the storefront figure for a variant is the sum over rows in active warehouses. The
warehouse (WMS) views use the same rows, so both always agree.

Ledger convention: on-hand changes are recorded with their signed quantity. Reservation
and reservation-release movements also carry the reserved quantity (negative / positive)
but do not change on-hand; exclude ``reservation`` and ``reservation_release`` types when
reconciling the ledger against ``quantity_on_hand``.

Lock order: whoever changes several variants in one transaction goes through them by variant id,
and the rows of one variant are locked by row id (``_lock_variant``). Two transactions that need
the same rows then wait for each other; in different orders PostgreSQL stops one of them with
"deadlock detected" (PROD-013).
"""

from __future__ import annotations

import threading
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import connection, transaction
from django.db.models import Count, F, IntegerField, QuerySet, Sum, Value
from django.db.models.functions import Greatest
from django.utils import timezone

from accounts.services import get_role_emails
from audit.services import record_audit_event
from common.services import is_enabled as is_flag_enabled
from inventory.models import (
    InventoryAdjustment,
    InventoryLevel,
    InventoryMovement,
    InventoryReservation,
    ReorderRule,
    Warehouse,
)

DEFAULT_REORDER_POINT = 5

_sqlite_locks_guard = threading.Lock()
_sqlite_variant_locks: dict[int, threading.Lock] = {}


def _get_variant_lock(variant_id: int) -> threading.Lock:
    with _sqlite_locks_guard:
        if variant_id not in _sqlite_variant_locks:
            _sqlite_variant_locks[variant_id] = threading.Lock()
        return _sqlite_variant_locks[variant_id]


# What a printed-to-order variant counts as available. Nothing is ever taken from it.
MADE_TO_ORDER_PIECES = 999


def _made_to_order(variant_ids: list[int] | None = None) -> set[int]:
    from catalog.services import made_to_order_variant_ids

    return made_to_order_variant_ids(variant_ids)


def _ats_expression() -> Any:
    return Greatest(
        F("quantity_on_hand")
        - F("quantity_reserved")
        - F("quantity_allocated")
        - F("quantity_damaged")
        - F("quantity_quarantine"),
        Value(0),
        output_field=IntegerField(),
    )


def _sellable_levels() -> QuerySet[InventoryLevel]:
    """Rows the shop may sell from: active warehouses, except bins marked as not sellable."""
    return InventoryLevel.objects.filter(warehouse__is_active=True).exclude(
        warehouse_location__is_sellable=False
    )


def _lock_variant(variant_id: int) -> None:
    """Lock every stock row of a variant, always in the same order (see "Lock order" above)."""
    list(
        InventoryLevel.objects.select_for_update()
        .filter(variant_id=variant_id)
        .order_by("pk")
        .values_list("pk", flat=True)
    )


def _lock_levels(variant_id: int) -> list[InventoryLevel]:
    """Lock this variant's rows and return the sellable ones, the fullest godown first."""
    _lock_variant(variant_id)
    return list(
        _sellable_levels()
        .select_for_update(of=("self",))
        .filter(variant_id=variant_id)
        .order_by("-quantity_on_hand", "pk")
    )


def _actor_user(actor: Any) -> Any:
    return actor if getattr(actor, "is_authenticated", False) else None


def get_available_to_sell(variant_id: int) -> int:
    """Storefront available quantity for one variant (same figure the WMS views show)."""
    if _made_to_order([variant_id]):
        return MADE_TO_ORDER_PIECES
    row = _sellable_levels().filter(variant_id=variant_id).aggregate(ats=Sum(_ats_expression()))
    return int(row["ats"] or 0)


def _reorder_points(variant_ids: list[int]) -> dict[int, int]:
    points: dict[int, int] = {}
    for rule in ReorderRule.objects.filter(variant_id__in=variant_ids, is_active=True):
        points[int(rule.variant_id)] = points.get(int(rule.variant_id), 0) + rule.reorder_point
    return points


def get_stock_status_map(variant_ids: list[int]) -> dict[int, dict[str, Any]]:
    """Batch-fetch stock availability for a list of variant IDs."""
    if not variant_ids:
        return {}
    show_low_stock = is_flag_enabled("show_low_stock_count")
    rows = (
        _sellable_levels()
        .filter(variant_id__in=variant_ids)
        .values("variant_id")
        .annotate(ats=Sum(_ats_expression()))
    )
    points = _reorder_points(variant_ids) if show_low_stock else {}
    result: dict[int, dict[str, Any]] = {}
    for row in rows:
        vid = int(row["variant_id"])
        avail = int(row["ats"] or 0)
        threshold = points.get(vid, DEFAULT_REORDER_POINT)
        low_count = avail if (show_low_stock and 0 < avail <= threshold) else None
        result[vid] = {
            "status": "in_stock" if avail > 0 else "out_of_stock",
            "available": avail,
            "low_stock_count": low_count,
        }
    for vid in _made_to_order(variant_ids):
        result[vid] = {
            "status": "in_stock",
            "available": MADE_TO_ORDER_PIECES,
            "low_stock_count": None,
        }
    return result


def get_held_quantities(owner_key: str) -> dict[int, int]:
    """Pieces per variant that this cart holds. They are no longer available to anybody else."""
    rows = (
        InventoryReservation.objects.filter(
            owner_key=owner_key,
            status=InventoryReservation.STATUS_ACTIVE,
            inventory_level__isnull=False,
        )
        .values("variant_id")
        .annotate(held=Sum("quantity"))
    )
    return {int(row["variant_id"]): int(row["held"]) for row in rows}


def get_in_stock_variant_ids() -> list[int]:
    """Return IDs of variants with positive available-to-sell stock."""
    rows = _sellable_levels().values("variant_id").annotate(ats=Sum(_ats_expression()))
    stocked = {int(r["variant_id"]) for r in rows if int(r["ats"] or 0) > 0}
    return sorted(stocked | _made_to_order())


def _release_one(res: InventoryReservation, *, status: str, note: str) -> None:
    if res.inventory_level_id is None:
        # WMS-only reservation that never held a level row: just close it.
        res.status = status
        res.released_at = timezone.now()
        res.save(update_fields=["status", "released_at"])
        return
    _lock_variant(res.variant_id)
    level = InventoryLevel.objects.select_for_update().get(pk=res.inventory_level_id)
    level.quantity_reserved = max(0, level.quantity_reserved - res.quantity)
    level.save(update_fields=["quantity_reserved", "updated_at"])
    res.status = status
    res.released_at = timezone.now()
    res.save(update_fields=["status", "released_at"])
    InventoryMovement.objects.create(
        variant_id=res.variant_id,
        warehouse_id=level.warehouse_id,
        warehouse_location_id=level.warehouse_location_id,
        movement_type="reservation_release",
        quantity=res.quantity,
        reference_type="cart",
        reference_id=res.owner_key[:100],
        notes=note,
    )


def reserve_stock(
    *,
    variant_id: int,
    owner_key: str,
    quantity: int,
    ttl_minutes: int = 15,
) -> InventoryReservation | None:
    """Atomically reserve stock for a cart/buyer using row-level locking.

    None for a printed-to-order variant: there is nothing to hold.
    """
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than zero.")
    if _made_to_order([variant_id]):
        release_reservation(owner_key=owner_key, variant_id=variant_id)  # from before the switch
        return None

    def _do_reserve() -> InventoryReservation:
        with transaction.atomic():
            now = timezone.now()
            # Replace any existing active hold for this owner + variant.
            existing = InventoryReservation.objects.select_for_update().filter(
                variant_id=variant_id,
                owner_key=owner_key,
                status=InventoryReservation.STATUS_ACTIVE,
            )
            for old in existing:
                _release_one(old, status=InventoryReservation.STATUS_RELEASED, note="Replaced")

            levels = _lock_levels(variant_id)
            chosen = next((lv for lv in levels if lv.available_to_sell >= quantity), None)
            if chosen is None:
                raise ValidationError("Insufficient stock available.")
            chosen.quantity_reserved += quantity
            chosen.save(update_fields=["quantity_reserved", "updated_at"])

            reservation = InventoryReservation.objects.create(
                variant_id=variant_id,
                warehouse_id=chosen.warehouse_id,
                inventory_level=chosen,
                owner_key=owner_key,
                quantity=quantity,
                reserved_at=now,
                expires_at=now + timedelta(minutes=ttl_minutes),
                status=InventoryReservation.STATUS_ACTIVE,
            )
            InventoryMovement.objects.create(
                variant_id=variant_id,
                warehouse_id=chosen.warehouse_id,
                warehouse_location_id=chosen.warehouse_location_id,
                movement_type="reservation",
                quantity=-quantity,
                reference_type="cart",
                reference_id=owner_key[:100],
                notes="Cart reservation",
            )
            return reservation

    if connection.vendor == "sqlite":
        with _get_variant_lock(variant_id):
            return _do_reserve()
    return _do_reserve()


@transaction.atomic
def release_reservation(*, owner_key: str, variant_id: int | None = None) -> int:
    """Release active reservations for an owner key."""
    qs = InventoryReservation.objects.select_for_update().filter(
        owner_key=owner_key, status=InventoryReservation.STATUS_ACTIVE
    )
    if variant_id is not None:
        qs = qs.filter(variant_id=variant_id)
    released = 0
    for res in qs.order_by("variant_id", "pk"):
        _release_one(
            res, status=InventoryReservation.STATUS_RELEASED, note="Cart reservation released"
        )
        released += 1
    return released


def release_expired_reservations() -> int:
    """Release all expired active reservations and check low-stock thresholds.

    Each in its own transaction, so that this job never keeps one customer's hold locked while it
    waits for another's. A hold that a checkout is using right now is left to that checkout.
    """
    expired = InventoryReservation.objects.filter(
        status=InventoryReservation.STATUS_ACTIVE,
        expires_at__lte=timezone.now(),
        inventory_level__isnull=False,
    )
    released = 0
    for pk in list(expired.order_by("pk").values_list("pk", flat=True)):
        with transaction.atomic():
            res = expired.select_for_update(skip_locked=True).filter(pk=pk).first()
            if res is None:
                continue
            _release_one(
                res,
                status=InventoryReservation.STATUS_EXPIRED,
                note="Expired reservation released",
            )
        released += 1
    check_low_stock_alerts()
    return released


def low_stock_variant_ids() -> set[int]:
    return {lv.variant_id for lv, _, _ in _low_stock_rows()}


def stocked_variant_ids() -> QuerySet[Any, Any]:
    """Variants with a stock row in a godown that sells, also when it says zero."""
    return _sellable_levels().order_by().values("variant_id").distinct()


def _low_stock_rows() -> list[tuple[InventoryLevel, int, int]]:
    rows = list(
        _sellable_levels().exclude(variant_id__in=_made_to_order()).select_related("warehouse")
    )
    rules = {
        (r.variant_id, r.warehouse_id): r.reorder_point
        for r in ReorderRule.objects.filter(is_active=True)
    }
    out = []
    for lv in rows:
        point = rules.get((lv.variant_id, lv.warehouse_id), DEFAULT_REORDER_POINT)
        if lv.available_to_sell <= point:
            out.append((lv, lv.available_to_sell, point))
    return out


def low_stock_level_ids() -> list[int]:
    """Stock rows at or below their reorder point, for the admin list and its home page."""
    return [lv.pk for lv, _, _ in _low_stock_rows()]


def check_low_stock_alerts() -> int:
    """Notify Inventory Managers when any row is at or below its reorder point."""
    low = _low_stock_rows()
    if not low:
        return 0
    recipients = get_role_emails("Inventory Manager")
    if recipients:
        lines = [
            f"- variant_id={lv.variant_id} @ {lv.warehouse.code}: "
            f"available={ats} (reorder point={point})"
            for lv, ats, point in low
        ]
        send_mail(
            subject="AVN Nexora Low Stock Alert",
            message="The following variants are at or below reorder threshold:\n\n"
            + "\n".join(lines),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
            fail_silently=True,
        )
    return len(low)


def _warehouse_level_for_update(variant_id: int, warehouse: Warehouse) -> InventoryLevel:
    """Lock (creating if needed) the warehouse-level row (no bin location)."""
    level, _ = InventoryLevel.objects.select_for_update().get_or_create(
        variant_id=variant_id,
        warehouse=warehouse,
        warehouse_location=None,
        defaults={"quantity_on_hand": 0},
    )
    return level


def get_reorder_point(variant_id: int, warehouse_id: int) -> int:
    rule = ReorderRule.objects.filter(variant_id=variant_id, warehouse_id=warehouse_id).first()
    return rule.reorder_point if rule else DEFAULT_REORDER_POINT


@transaction.atomic
def adjust_stock(
    *,
    variant_id: int,
    warehouse: Warehouse,
    quantity_delta: int,
    reorder_threshold: int | None = None,
    reason: str = "Manual stock adjustment",
    actor: Any = None,
    movement_type: str | None = None,
) -> InventoryLevel:
    """Adjust on-hand stock on the warehouse-level row, write the ledger and audit log."""
    level = _warehouse_level_for_update(variant_id, warehouse)
    old_qty = level.quantity_on_hand
    new_qty = old_qty + quantity_delta
    if new_qty < level.quantity_reserved + level.quantity_allocated:
        raise ValidationError("Stock on hand cannot drop below reserved quantity.")
    level.quantity_on_hand = new_qty
    level.save(update_fields=["quantity_on_hand", "updated_at"])
    if reorder_threshold is not None:
        ReorderRule.objects.update_or_create(
            variant_id=variant_id,
            warehouse=warehouse,
            defaults={"reorder_point": reorder_threshold},
        )
    movement = InventoryMovement.objects.create(
        variant_id=variant_id,
        warehouse=warehouse,
        movement_type=movement_type
        or ("adjustment_in" if quantity_delta >= 0 else "adjustment_out"),
        quantity=quantity_delta,
        reference_type="stock_adjustment",
        notes=reason[:255],
        performed_by=_actor_user(actor),
    )
    level._last_movement_id = movement.pk  # type: ignore[attr-defined]
    if actor is not None:
        record_audit_event(
            action="update",
            model_name="inventory.InventoryLevel",
            object_id=str(level.pk),
            actor=actor,
            old_values={"quantity_on_hand": old_qty},
            new_values={"quantity_on_hand": new_qty, "reason": reason},
        )
    return level


def list_active_warehouses() -> list[tuple[int, str, str]]:
    """Return (id, code, name) tuples for active warehouses."""
    return [
        (w.pk, w.code, w.name) for w in Warehouse.objects.filter(is_active=True).order_by("code")
    ]


def get_stock_by_warehouse(variant_id: int) -> list[dict[str, Any]]:
    """Read only: one row per godown that holds the variant, for staff screens (scanner)."""
    totals: dict[int, dict[str, Any]] = {}
    levels = InventoryLevel.objects.filter(variant_id=variant_id).select_related("warehouse")
    for level in levels.order_by("warehouse__code"):
        row = totals.setdefault(
            level.warehouse_id,
            {
                "code": level.warehouse.code,
                "name": level.warehouse.name,
                "on_hand": 0,
                "reserved": 0,
                "available": 0,
                "damaged": 0,
            },
        )
        row["on_hand"] += level.quantity_on_hand
        row["reserved"] += level.quantity_reserved + level.quantity_allocated
        row["available"] += level.available_to_sell
        row["damaged"] += level.quantity_damaged
    return list(totals.values())


def get_stock_per_warehouse_summary() -> list[dict[str, Any]]:
    """Read only: units on hand and variants held per active godown, for the seller dashboard."""
    rows = (
        InventoryLevel.objects.filter(warehouse__is_active=True)
        .values("warehouse__code", "warehouse__name")
        .annotate(on_hand=Sum("quantity_on_hand"), variants=Count("variant_id", distinct=True))
        .order_by("warehouse__code")
    )
    return [
        {
            "code": r["warehouse__code"],
            "name": r["warehouse__name"],
            "on_hand": r["on_hand"] or 0,
            "variants": r["variants"],
        }
        for r in rows
    ]


@transaction.atomic
def request_stock_change(
    *,
    variant_id: int,
    warehouse_id: int,
    quantity_delta: int,
    reorder_threshold: int | None = None,
    reason: str = "Manual stock adjustment",
    actor: Any = None,
) -> InventoryLevel | InventoryAdjustment:
    """A stock change typed by staff: applied now, or saved for a second person to approve.

    Above ``STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT`` units it returns a pending adjustment and the
    stock stays as it is (PROD-104). Staff screens call this, never ``adjust_stock``.
    """
    warehouse = Warehouse.objects.get(pk=warehouse_id)
    if abs(quantity_delta) <= settings.STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT:
        return adjust_stock(
            variant_id=variant_id,
            warehouse=warehouse,
            quantity_delta=quantity_delta,
            reorder_threshold=reorder_threshold,
            reason=reason,
            actor=actor,
        )
    if reorder_threshold is not None:
        ReorderRule.objects.update_or_create(
            variant_id=variant_id,
            warehouse=warehouse,
            defaults={"reorder_point": reorder_threshold},
        )
    adjustment = InventoryAdjustment.objects.create(
        variant_id=variant_id,
        warehouse=warehouse,
        adjustment_type="adjustment_in" if quantity_delta >= 0 else "adjustment_out",
        quantity=quantity_delta,
        reason=reason[:255],
        requested_by=_actor_user(actor),
    )
    record_audit_event(
        action="create",
        model_name="inventory.InventoryAdjustment",
        object_id=str(adjustment.pk),
        actor=actor,
        new_values={"status": adjustment.status, "quantity": quantity_delta, "reason": reason},
    )
    return adjustment


@transaction.atomic
def consume_spool_from_inventory(
    *,
    variant_id: int,
    warehouse_id: int,
    reason: str,
    actor: Any = None,
) -> int:
    """Deduct 1 spool unit from inventory and return the InventoryMovement ID."""
    level = adjust_stock(
        variant_id=variant_id,
        warehouse=Warehouse.objects.get(pk=warehouse_id),
        quantity_delta=-1,
        reason=reason,
        actor=actor,
        movement_type="manufacturing_consumption",
    )
    return int(level._last_movement_id)  # type: ignore[attr-defined]


@transaction.atomic
def commit_reservation(
    *,
    owner_key: str,
    variant_id: int,
    quantity: int,
    reference_id: str,
) -> int | None:
    """Convert an active reservation into a committed sale; returns the warehouse ID.

    None for a printed-to-order variant: the sale takes nothing out of stock.
    """
    if _made_to_order([variant_id]):
        release_reservation(owner_key=owner_key, variant_id=variant_id)
        return None
    res = (
        InventoryReservation.objects.select_for_update()
        .filter(
            owner_key=owner_key,
            variant_id=variant_id,
            status=InventoryReservation.STATUS_ACTIVE,
            inventory_level__isnull=False,
        )
        .first()
    )
    if res is not None and res.inventory_level_id is not None:  # filter guarantees the level
        if res.quantity < quantity:
            raise ValidationError("Reserved quantity is less than requested order quantity.")
        level = InventoryLevel.objects.select_for_update().get(pk=res.inventory_level_id)
        if level.quantity_on_hand < quantity:
            raise ValidationError("Insufficient stock on hand.")
        level.quantity_reserved = max(0, level.quantity_reserved - res.quantity)
        level.quantity_on_hand -= quantity
        level.save(update_fields=["quantity_on_hand", "quantity_reserved", "updated_at"])
        res.status = InventoryReservation.STATUS_CONSUMED
        res.released_at = timezone.now()
        res.save(update_fields=["status", "released_at"])
    else:
        levels = _lock_levels(variant_id)
        chosen = next((lv for lv in levels if lv.available_to_sell >= quantity), None)
        if chosen is None:
            raise ValidationError("Insufficient stock available to commit order.")
        chosen.quantity_on_hand -= quantity
        chosen.save(update_fields=["quantity_on_hand", "updated_at"])
        level = chosen

    InventoryMovement.objects.create(
        variant_id=variant_id,
        warehouse_id=level.warehouse_id,
        warehouse_location_id=level.warehouse_location_id,
        movement_type="sale",
        quantity=-quantity,
        reference_type="order",
        reference_id=reference_id,
        notes="Order placed",
    )
    return int(level.warehouse_id)


@transaction.atomic
def restore_committed_stock(
    *,
    variant_id: int,
    quantity: int,
    reference_id: str,
    movement_type: str = "sale_cancel",
    order_number: str = "",
) -> None:
    """Put committed stock back (order cancelled before shipment, or an approved return).

    It goes to the warehouse the order was sold from. ``order_number`` names the order when
    ``reference_id`` is something else, such as a return.
    """
    sale = (
        InventoryMovement.objects.filter(
            variant_id=variant_id,
            movement_type="sale",
            reference_id=order_number or reference_id,
        )
        .order_by("-created_at", "-id")
        .first()
    )
    if sale is not None:
        warehouse = Warehouse.objects.get(pk=sale.warehouse_id)
    elif movement_type == "sale_cancel" or _made_to_order([variant_id]):
        return  # the order never took stock (printed to order, or a converted B2B purchase order)
    else:
        existing = _sellable_levels().filter(variant_id=variant_id).first()
        if existing is not None:
            warehouse = existing.warehouse
        else:
            fallback = Warehouse.objects.filter(is_active=True).first()
            if fallback is None:
                return
            warehouse = fallback
    level = _warehouse_level_for_update(variant_id, warehouse)
    level.quantity_on_hand += quantity
    level.save(update_fields=["quantity_on_hand", "updated_at"])
    InventoryMovement.objects.create(
        variant_id=variant_id,
        warehouse=warehouse,
        movement_type=movement_type,
        quantity=quantity,
        reference_type="order" if movement_type == "sale_cancel" else "return",
        reference_id=reference_id,
        notes=(
            "Order cancelled before shipment"
            if movement_type == "sale_cancel"
            else "Returned item restocked"
        ),
    )
