from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from audit.services import record_audit_event
from catalog.services import get_variant_info
from inventory.models import (
    GoodsReceipt,
    GoodsReceiptItem,
    InventoryAdjustment,
    InventoryBatch,
    InventoryLevel,
    InventoryMovement,
    InventoryTransfer,
    PurchaseOrder,
    PurchaseOrderItem,
    ReorderRule,
    SerialNumber,
    Warehouse,
    WarehouseLocation,
)
from inventory.services import _lock_variant


@transaction.atomic
def record_opening_stock(
    *,
    variant_id: int,
    warehouse: Warehouse,
    location: WarehouseLocation | None,
    quantity: int,
    idempotency_key: str,
    actor: Any = None,
) -> InventoryLevel:
    """Idempotently record opening stock and create an immutable InventoryMovement."""
    if quantity < 0:
        raise ValidationError("Opening stock quantity cannot be negative.")
    recorded = InventoryMovement.objects.filter(idempotency_key=idempotency_key).first()
    if recorded is not None:
        if recorded.quantity != quantity:
            raise ValidationError(
                f"Opening stock was already recorded as {recorded.quantity}, so {quantity} was "
                "not saved. Use a stock adjustment to change it."
            )
        level = InventoryLevel.objects.get(
            variant_id=variant_id, warehouse=warehouse, warehouse_location=location
        )
        return level

    level, _ = InventoryLevel.objects.select_for_update().get_or_create(
        variant_id=variant_id,
        warehouse=warehouse,
        warehouse_location=location,
        defaults={"quantity_on_hand": 0},
    )
    level.quantity_on_hand = F("quantity_on_hand") + quantity
    level.last_stock_count_at = timezone.now()
    level.save(update_fields=["quantity_on_hand", "last_stock_count_at", "updated_at"])
    level.refresh_from_db()

    InventoryMovement.objects.create(
        variant_id=variant_id,
        warehouse=warehouse,
        warehouse_location=location,
        movement_type="opening_stock",
        quantity=quantity,
        reference_type="opening_stock",
        reference_id=idempotency_key,
        idempotency_key=idempotency_key,
        notes="Opening stock import",
        performed_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    return level


@transaction.atomic
def record_stock_recount(
    *, variant_id: int, warehouse: Warehouse, counted: int, count_ref: str, actor: Any = None
) -> None:
    """Make a warehouse's on-hand total for one variant equal a physical count.

    The difference is saved as approved adjustments. Each ``count_ref`` applies once per variant
    and warehouse: repeating an old count after a sale would put the sold units back.
    """
    if counted < 0:
        raise ValidationError("Counted quantity cannot be negative.")
    # Lock the warehouse first, so two uploads of the same sheet cannot both apply.
    warehouse = Warehouse.objects.select_for_update().get(pk=warehouse.pk)
    prefix = f"Stock recount {count_ref}: counted "
    reason = f"{prefix}{counted}"
    earlier = InventoryAdjustment.objects.filter(
        variant_id=variant_id, warehouse=warehouse, reason__startswith=prefix
    ).first()
    if earlier is not None:
        if earlier.reason != reason:
            raise ValidationError(
                f"'{count_ref}' was already saved as {earlier.reason.removeprefix(prefix)}, so "
                f"{counted} was not saved. Count again and use a new count_ref."
            )
        return

    levels = list(
        InventoryLevel.objects.select_for_update(of=("self",))
        .filter(variant_id=variant_id, warehouse=warehouse)
        .order_by("-quantity_on_hand", "pk")
    )
    held = sum(lv.quantity_reserved + lv.quantity_allocated for lv in levels)
    if counted < held:
        raise ValidationError(
            f"Counted {counted}, but {held} are held by carts or orders. "
            "Try again once those are released."
        )
    difference = counted - sum(lv.quantity_on_hand for lv in levels)
    changes: list[tuple[WarehouseLocation | None, int]] = []
    if difference >= 0:  # 0 is saved too, as proof that this item was counted
        changes.append((levels[0].warehouse_location if levels else None, difference))
    else:
        missing = -difference
        for lv in levels:
            free = lv.quantity_on_hand - lv.quantity_reserved - lv.quantity_allocated
            if take := min(free, missing):
                changes.append((lv.warehouse_location, -take))
                missing -= take

    for location, quantity in changes:
        adjustment = InventoryAdjustment.objects.create(
            variant_id=variant_id,
            warehouse=warehouse,
            warehouse_location=location,
            adjustment_type="adjustment_in" if quantity >= 0 else "adjustment_out",
            quantity=quantity,
            reason=reason,
            requested_by=actor if getattr(actor, "is_authenticated", False) else None,
        )
        # A counted stock level is the count itself: no second person to wait for.
        approve_adjustment(adjustment, actor=actor, from_count=True)
    InventoryLevel.objects.filter(variant_id=variant_id, warehouse=warehouse).update(
        last_stock_count_at=timezone.now()
    )


@transaction.atomic
def approve_adjustment(
    adjustment: InventoryAdjustment, *, actor: Any, from_count: bool = False
) -> InventoryAdjustment:
    """Apply a pending stock change.

    Above ``STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT`` units, whoever asked for it may not approve it
    (PROD-104, owner 2026-12-21). Changes written by a stock count are exempt.
    """
    adjustment = InventoryAdjustment.objects.select_for_update().get(pk=adjustment.pk)
    if adjustment.status != InventoryAdjustment.STATUS_PENDING:
        raise ValidationError("Adjustment is already processed.")
    level, _ = InventoryLevel.objects.select_for_update().get_or_create(
        variant_id=adjustment.variant_id,
        warehouse=adjustment.warehouse,
        warehouse_location=adjustment.warehouse_location,
        defaults={"quantity_on_hand": 0},
    )
    new_qty = level.quantity_on_hand + adjustment.quantity
    if new_qty < 0:
        raise ValidationError("Adjustment would result in negative on-hand stock.")
    if new_qty < level.quantity_reserved + level.quantity_allocated:
        raise ValidationError(
            "Adjustment would drop on-hand stock below quantity reserved by carts or orders."
        )
    limit = settings.STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT
    asker = adjustment.requested_by_id
    if not from_count and abs(adjustment.quantity) > limit:
        if asker is None or asker == getattr(actor, "pk", None):
            raise ValidationError(
                f"A change of more than {limit} units needs a second person: someone other than "
                "the one who asked for it must approve it."
            )
    level.quantity_on_hand = new_qty
    level.save(update_fields=["quantity_on_hand", "updated_at"])

    adjustment.status = InventoryAdjustment.STATUS_APPROVED
    adjustment.approved_by = actor if getattr(actor, "is_authenticated", False) else None
    adjustment.approved_at = timezone.now()
    adjustment.save(update_fields=["status", "approved_by", "approved_at"])

    InventoryMovement.objects.create(
        variant_id=adjustment.variant_id,
        warehouse=adjustment.warehouse,
        warehouse_location=adjustment.warehouse_location,
        batch=adjustment.batch,
        movement_type="adjustment_in" if adjustment.quantity >= 0 else "adjustment_out",
        quantity=adjustment.quantity,
        reference_type="adjustment",
        reference_id=str(adjustment.pk),
        idempotency_key=f"adj-{adjustment.pk}",
        notes=adjustment.reason,
        performed_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    record_audit_event(
        action="update",
        model_name="inventory.InventoryAdjustment",
        object_id=str(adjustment.pk),
        actor=actor,
        new_values={"status": "approved", "quantity": adjustment.quantity},
    )
    return adjustment


@transaction.atomic
def dispatch_transfer(transfer: InventoryTransfer, *, actor: Any) -> InventoryTransfer:
    transfer = InventoryTransfer.objects.select_for_update().get(pk=transfer.pk)
    if transfer.status != InventoryTransfer.STATUS_DRAFT:
        raise ValidationError("Only draft transfers can be dispatched.")
    for item in transfer.items.order_by("variant_id", "pk"):  # lock order: inventory.services
        _lock_variant(item.variant_id)
        rows = (
            InventoryLevel.objects.select_for_update()
            .filter(variant_id=item.variant_id, warehouse=transfer.source_warehouse)
            .order_by("-quantity_on_hand", "pk")
        )
        src_level = next((r for r in rows if r.available_to_sell >= item.requested_quantity), None)
        if src_level is None:
            raise ValidationError(f"Insufficient available stock for variant {item.variant_id}.")
        src_level.quantity_on_hand -= item.requested_quantity
        src_level.save(update_fields=["quantity_on_hand", "updated_at"])

        dst_level, _ = InventoryLevel.objects.select_for_update().get_or_create(
            variant_id=item.variant_id,
            warehouse=transfer.destination_warehouse,
            warehouse_location=None,
            defaults={"quantity_on_hand": 0},
        )
        dst_level.quantity_in_transit += item.requested_quantity
        dst_level.save(update_fields=["quantity_in_transit", "updated_at"])

        item.dispatched_quantity = item.requested_quantity
        item.save(update_fields=["dispatched_quantity"])

        InventoryMovement.objects.create(
            variant_id=item.variant_id,
            warehouse=transfer.source_warehouse,
            warehouse_location_id=src_level.warehouse_location_id,
            batch=item.batch,
            movement_type="transfer_out",
            quantity=-item.requested_quantity,
            reference_type="transfer",
            reference_id=transfer.transfer_number,
            idempotency_key=f"tr-out-{transfer.pk}-{item.pk}",
            performed_by=actor if getattr(actor, "is_authenticated", False) else None,
        )

    transfer.status = InventoryTransfer.STATUS_IN_TRANSIT
    transfer.approved_by = actor if getattr(actor, "is_authenticated", False) else None
    transfer.dispatched_at = timezone.now()
    transfer.save(update_fields=["status", "approved_by", "dispatched_at"])
    return transfer


@transaction.atomic
def receive_transfer(transfer: InventoryTransfer, *, actor: Any) -> InventoryTransfer:
    transfer = InventoryTransfer.objects.select_for_update().get(pk=transfer.pk)
    if transfer.status != InventoryTransfer.STATUS_IN_TRANSIT:
        raise ValidationError("Only in-transit transfers can be received.")
    for item in transfer.items.order_by("variant_id", "pk"):  # lock order: inventory.services
        dst_level, _ = InventoryLevel.objects.select_for_update().get_or_create(
            variant_id=item.variant_id,
            warehouse=transfer.destination_warehouse,
            warehouse_location=None,
            defaults={"quantity_on_hand": 0},
        )
        qty = item.dispatched_quantity
        dst_level.quantity_in_transit = max(0, dst_level.quantity_in_transit - qty)
        dst_level.quantity_on_hand += qty
        dst_level.save(update_fields=["quantity_in_transit", "quantity_on_hand", "updated_at"])
        item.received_quantity = qty
        item.save(update_fields=["received_quantity"])

        InventoryMovement.objects.create(
            variant_id=item.variant_id,
            warehouse=transfer.destination_warehouse,
            batch=item.batch,
            movement_type="transfer_in",
            quantity=qty,
            reference_type="transfer",
            reference_id=transfer.transfer_number,
            idempotency_key=f"tr-in-{transfer.pk}-{item.pk}",
            performed_by=actor if getattr(actor, "is_authenticated", False) else None,
        )

    transfer.status = InventoryTransfer.STATUS_RECEIVED
    transfer.received_at = timezone.now()
    transfer.save(update_fields=["status", "received_at"])
    return transfer


@transaction.atomic
def receive_goods_against_po(
    *,
    po: PurchaseOrder,
    items_payload: list[dict[str, Any]],
    actor: Any,
    receipt_number: str = "",
    supplier_invoice_number: str = "",
) -> GoodsReceipt:
    """Create GoodsReceipt, enforce PO limits, increment stock, and write ledger movements.

    Only an approved (or partly received) order is received. Rows with nothing received are
    skipped. Without a receipt number, one is made from the order number.
    """
    po = PurchaseOrder.objects.select_for_update().get(pk=po.pk)
    if po.status not in (PurchaseOrder.STATUS_APPROVED, PurchaseOrder.STATUS_PARTIALLY_RECEIVED):
        raise ValidationError(
            f"The supplier order is {po.get_status_display().lower()}: only an approved order "
            "can be received."
        )
    rows = []
    for row in items_payload:
        accepted = int(row.get("accepted_quantity") or 0)
        rejected = int(row.get("rejected_quantity") or 0)
        if accepted < 0 or rejected < 0:
            raise ValidationError("Quantities cannot be negative.")
        if accepted or rejected:
            rows.append({**row, "accepted_quantity": accepted, "rejected_quantity": rejected})
    if not rows:
        raise ValidationError("Enter at least one quantity received.")
    variant_of = dict(po.items.values_list("pk", "variant_id"))
    rows.sort(key=lambda row: variant_of.get(int(row["po_item_id"]), 0))  # inventory.services
    if not receipt_number:
        receipt_number = f"GRN-{po.purchase_order_number}-{po.goods_receipts.count() + 1}"

    grn = GoodsReceipt.objects.create(
        receipt_number=receipt_number,
        purchase_order=po,
        warehouse=po.warehouse,
        supplier_invoice_number=supplier_invoice_number,
        received_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    for row in rows:
        po_item = PurchaseOrderItem.objects.select_for_update().get(
            pk=row["po_item_id"], purchase_order=po
        )
        accepted = int(row["accepted_quantity"])
        rejected = int(row.get("rejected_quantity", 0))
        received = accepted + rejected
        remaining = po_item.ordered_quantity - po_item.received_quantity
        if received > remaining:
            raise ValidationError(
                f"Cannot receive {received} units for variant {po_item.variant_id}; "
                f"only {remaining} remaining on PO."
            )
        po_item.received_quantity += accepted
        po_item.rejected_quantity += rejected
        po_item.save(update_fields=["received_quantity", "rejected_quantity"])

        GoodsReceiptItem.objects.create(
            goods_receipt=grn,
            purchase_order_item=po_item,
            variant_id=po_item.variant_id,
            received_quantity=received,
            accepted_quantity=accepted,
            rejected_quantity=rejected,
            unit_cost=po_item.unit_cost,
        )
        if accepted > 0:
            level, _ = InventoryLevel.objects.select_for_update().get_or_create(
                variant_id=po_item.variant_id,
                warehouse=po.warehouse,
                warehouse_location=None,
                defaults={"quantity_on_hand": 0},
            )
            level.quantity_on_hand += accepted
            level.save(update_fields=["quantity_on_hand", "updated_at"])
            InventoryMovement.objects.create(
                variant_id=po_item.variant_id,
                warehouse=po.warehouse,
                movement_type="purchase_receipt",
                quantity=accepted,
                reference_type="goods_receipt",
                reference_id=grn.receipt_number,
                idempotency_key=f"grn-{grn.pk}-{po_item.pk}",
                performed_by=actor if getattr(actor, "is_authenticated", False) else None,
            )

    all_done = all(
        i.received_quantity >= i.ordered_quantity for i in po.items.all()
    )
    po.status = (
        PurchaseOrder.STATUS_RECEIVED if all_done else PurchaseOrder.STATUS_PARTIALLY_RECEIVED
    )
    po.save(update_fields=["status"])
    return grn


def get_inventory_reports() -> dict[str, Any]:
    """Build stock availability, low-stock, expiring batch, and valuation summary."""
    levels = list(InventoryLevel.objects.select_related("warehouse", "warehouse_location"))
    rules = {
        (r.variant_id, r.warehouse_id): r
        for r in ReorderRule.objects.filter(is_active=True)
    }
    low_stock: list[dict[str, Any]] = []
    out_of_stock: list[dict[str, Any]] = []
    total_units = 0
    total_ats = 0

    for lv in levels:
        total_units += lv.quantity_on_hand
        bin_ = lv.warehouse_location
        ats = lv.available_to_sell if bin_ is None or bin_.is_sellable else 0
        if lv.warehouse.is_active:  # as on the storefront
            total_ats += ats
        rule = rules.get((lv.variant_id, lv.warehouse_id))
        if ats == 0:
            out_of_stock.append({"variant_id": lv.variant_id, "warehouse": lv.warehouse.code})
        elif rule and ats <= rule.reorder_point:
            low_stock.append(
                {
                    "variant_id": lv.variant_id,
                    "warehouse": lv.warehouse.code,
                    "available_to_sell": ats,
                    "reorder_point": rule.reorder_point,
                }
            )

    expiring_batches = list(
        InventoryBatch.objects.filter(
            is_active=True, expiry_date__isnull=False
        ).values("batch_number", "variant_id", "expiry_date", "quantity")[:50]
    )

    valued_total = Decimal("0.00")
    missing_cost_batches = 0
    for batch in InventoryBatch.objects.filter(is_active=True, quantity__gt=0):
        if batch.unit_cost is None:
            missing_cost_batches += 1
        else:
            valued_total += batch.unit_cost * batch.quantity

    return {
        "total_on_hand_units": total_units,
        "total_available_to_sell": total_ats,
        "low_stock_count": len(low_stock),
        "low_stock": low_stock,
        "out_of_stock_count": len(out_of_stock),
        "expiring_batches": expiring_batches,
        "known_batch_valuation_inr": str(valued_total),
        "batches_missing_cost": missing_cost_batches,
        "serial_count": SerialNumber.objects.count(),
        "warehouse_count": Warehouse.objects.filter(is_active=True).count(),
        "sample_variant_check": get_variant_info(levels[0].variant_id) if levels else None,
    }
