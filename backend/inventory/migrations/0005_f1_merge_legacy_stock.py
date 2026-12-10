"""F1: make InventoryLevel / InventoryReservation / InventoryMovement the only stock truth.

Before F1 the storefront (cart, checkout, orders, returns, manufacturing) wrote the legacy
StockLevel / StockReservation / StockMovement tables, while the warehouse screens wrote
InventoryLevel and *overwrote* StockLevel with InventoryLevel totals after each WMS action.
StockLevel therefore always held the most recent figure (WMS total + storefront changes
since the last WMS action), so it wins when the two disagree.

For each (variant, warehouse):
* on-hand: the warehouse-level InventoryLevel row (no bin location) is created or adjusted
  so that the warehouse total equals StockLevel.quantity_on_hand. Any difference is
  written to the ledger as a ``legacy_merge`` adjustment and printed.
* reserved: each *active* legacy StockReservation becomes an InventoryReservation on that
  row (same owner key, quantity and expiry) and is added to quantity_reserved. Holds that
  no longer fit (reserved + allocated > on_hand) are skipped and printed: they would have
  failed at checkout anyway.
* ledger: every legacy StockMovement is copied into InventoryMovement with a
  ``legacy-stockmovement-<id>`` idempotency key, so order-cancellation restocks can still
  find the original sale by its order number.
* manufacturing Spool.inventory_movement_id values pointing at legacy movements are
  re-pointed to the copied InventoryMovement rows.

The legacy tables are left untouched (read-only) for audit. Re-running is safe: copies are
keyed by idempotency key and the on-hand merge is skipped once a legacy_merge row exists.
"""

from django.db import migrations

LEGACY_TYPE_MAP = {
    "restock": "adjustment_in",
    "adjustment": None,  # sign decides adjustment_in / adjustment_out
    "sale": "sale",
    "reserve": "reservation",
    "release": "reservation_release",
}


def merge(apps, schema_editor):
    StockLevel = apps.get_model("inventory", "StockLevel")
    StockReservation = apps.get_model("inventory", "StockReservation")
    StockMovement = apps.get_model("inventory", "StockMovement")
    InventoryLevel = apps.get_model("inventory", "InventoryLevel")
    InventoryReservation = apps.get_model("inventory", "InventoryReservation")
    InventoryMovement = apps.get_model("inventory", "InventoryMovement")
    Spool = apps.get_model("manufacturing", "Spool")

    report = []

    # 1. Ledger copy (first, so the on-hand merge below is recorded after history).
    id_map = {}
    for mv in StockMovement.objects.all().order_by("id"):
        key = f"legacy-stockmovement-{mv.pk}"
        existing = InventoryMovement.objects.filter(idempotency_key=key).first()
        if existing is None:
            mtype = LEGACY_TYPE_MAP.get(mv.movement_type)
            if mtype is None:
                mtype = "adjustment_in" if mv.quantity_delta >= 0 else "adjustment_out"
            existing = InventoryMovement.objects.create(
                variant_id=mv.variant_id,
                warehouse_id=mv.warehouse_id,
                movement_type=mtype,
                quantity=mv.quantity_delta,
                reference_type="legacy_stock_movement",
                reference_id=mv.reference_id,
                idempotency_key=key,
                notes=f"[legacy] {mv.reason}"[:255],
                created_at=mv.created_at,
            )
        id_map[mv.pk] = existing.pk

    # 2. On-hand merge.
    for sl in StockLevel.objects.all().order_by("variant_id", "warehouse_id"):
        merge_key = f"legacy-merge-{sl.variant_id}-{sl.warehouse_id}"
        if InventoryMovement.objects.filter(idempotency_key=merge_key).exists():
            continue
        rows = InventoryLevel.objects.filter(variant_id=sl.variant_id, warehouse_id=sl.warehouse_id)
        wms_total = sum(r.quantity_on_hand for r in rows)
        level, _ = InventoryLevel.objects.get_or_create(
            variant_id=sl.variant_id,
            warehouse_id=sl.warehouse_id,
            warehouse_location=None,
            defaults={"quantity_on_hand": 0},
        )
        delta = sl.quantity_on_hand - wms_total
        if delta and level.quantity_on_hand + delta < 0:
            report.append(
                f"variant {sl.variant_id} @ wh {sl.warehouse_id}: legacy on_hand "
                f"{sl.quantity_on_hand} vs WMS {wms_total}; cannot remove {-delta} from the "
                f"unlocated row ({level.quantity_on_hand}); left WMS figure in place"
            )
            delta = 0
        if delta:
            level.quantity_on_hand += delta
            level.save(update_fields=["quantity_on_hand"])
            report.append(
                f"variant {sl.variant_id} @ wh {sl.warehouse_id}: on_hand set to legacy "
                f"{sl.quantity_on_hand} (WMS had {wms_total}, delta {delta:+d})"
            )
        InventoryMovement.objects.create(
            variant_id=sl.variant_id,
            warehouse_id=sl.warehouse_id,
            movement_type="adjustment_in" if delta >= 0 else "adjustment_out",
            quantity=delta,
            reference_type="legacy_merge",
            idempotency_key=merge_key,
            notes="F1 merge of legacy StockLevel into InventoryLevel",
        )
        if sl.reorder_threshold != 5:
            ReorderRule = apps.get_model("inventory", "ReorderRule")
            ReorderRule.objects.get_or_create(
                variant_id=sl.variant_id,
                warehouse_id=sl.warehouse_id,
                defaults={"reorder_point": sl.reorder_threshold},
            )

    # 3. Active reservations.
    for res in StockReservation.objects.filter(status="active").order_by("id"):
        key = f"legacy-stockreservation-{res.pk}"
        if InventoryReservation.objects.filter(idempotency_key=key).exists():
            continue
        level, _ = InventoryLevel.objects.get_or_create(
            variant_id=res.variant_id,
            warehouse_id=res.warehouse_id,
            warehouse_location=None,
            defaults={"quantity_on_hand": 0},
        )
        if (
            level.quantity_reserved + level.quantity_allocated + res.quantity
            > level.quantity_on_hand
        ):
            report.append(
                f"legacy reservation {res.pk} ({res.owner_key}, variant {res.variant_id}, "
                f"qty {res.quantity}) skipped: exceeds on-hand"
            )
            continue
        level.quantity_reserved += res.quantity
        level.save(update_fields=["quantity_reserved"])
        InventoryReservation.objects.create(
            variant_id=res.variant_id,
            warehouse_id=res.warehouse_id,
            inventory_level=level,
            owner_key=res.owner_key,
            quantity=res.quantity,
            status="active",
            reserved_at=res.created_at,
            expires_at=res.expires_at,
            idempotency_key=key,
        )

    # 4. Spools that recorded a legacy movement id.
    for spool in Spool.objects.exclude(inventory_movement_id__isnull=True):
        new_id = id_map.get(spool.inventory_movement_id)
        if new_id and new_id != spool.inventory_movement_id:
            Spool.objects.filter(pk=spool.pk).update(inventory_movement_id=new_id)

    if report:
        print("\n  [inventory 0005] legacy stock merge report:")
        for line in report:
            print("   -", line)


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0004_f1_reservation_fields"),
        ("manufacturing", "0005_qcchecklisttemplate_jobcostrecord_packingchecklist_and_more"),
    ]

    operations = [migrations.RunPython(merge, migrations.RunPython.noop)]
