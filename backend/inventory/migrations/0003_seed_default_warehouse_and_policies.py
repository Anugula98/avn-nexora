from django.db import migrations

LOCATIONS = [
    ("RECV", "Goods Receiving", "receiving", False),
    ("FIL", "Filament Storage", "zone", True),
    ("RES", "Resin Storage", "zone", True),
    ("PRN", "3D Printer Storage", "zone", True),
    ("SCN", "Scanner Storage", "zone", True),
    ("ACC", "Accessories Storage", "zone", True),
    ("SPR", "Spare Parts Storage", "zone", True),
    ("FG", "Finished Goods", "zone", True),
    ("RAW", "Manufacturing Raw Materials", "zone", False),
    ("PACK", "Packing Area", "packing", False),
    ("RET", "Customer Returns", "quarantine", False),
    ("QC", "Quality Inspection", "quarantine", False),
    ("DMG", "Damaged Stock", "damaged", False),
]

POLICIES = [
    ("ready-stock", "Ready Stock", "unit", "ready_stock", False, False, True, False, False, False),
    ("batch-tracked", "Batch & Expiry Tracked", "batch", "ready_stock", False, False, True, True, False, True),
    ("serial-tracked", "Serial Tracked", "serial", "ready_stock", False, False, True, False, True, False),
    ("made-to-order", "Made to Order", "custom", "made_to_order", True, False, False, False, False, False),
    ("service-capacity", "Service / Capacity", "capacity", "service", False, False, False, False, False, False),
]


def seed_wms_defaults(apps, schema_editor):
    Warehouse = apps.get_model("inventory", "Warehouse")
    WarehouseLocation = apps.get_model("inventory", "WarehouseLocation")
    StockPolicy = apps.get_model("inventory", "StockPolicy")

    wh, _ = Warehouse.objects.get_or_create(
        code="AVN-WH-001",
        defaults={
            "name": "AVN Nexora Main Warehouse",
            "warehouse_type": "warehouse",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pin_code": "560001",
            "postal_code": "560001",
            "country_code": "IN",
            "is_default": True,
            "is_active": True,
        },
    )
    for code, name, ltype, sellable in LOCATIONS:
        WarehouseLocation.objects.get_or_create(
            warehouse=wh,
            code=code,
            defaults={
                "name": name,
                "location_type": ltype,
                "is_sellable": sellable,
                "is_active": True,
            },
        )

    for code, name, tracking, fulfill, bo, po, res, batch, serial, exp in POLICIES:
        StockPolicy.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "tracking_method": tracking,
                "fulfillment_method": fulfill,
                "allow_backorder": bo,
                "allow_preorder": po,
                "reservation_enabled": res,
                "batch_tracking_enabled": batch,
                "serial_tracking_enabled": serial,
                "expiry_tracking_enabled": exp,
                "is_active": True,
            },
        )


def unseed_wms_defaults(apps, schema_editor):
    Warehouse = apps.get_model("inventory", "Warehouse")
    StockPolicy = apps.get_model("inventory", "StockPolicy")
    Warehouse.objects.filter(code="AVN-WH-001").delete()
    StockPolicy.objects.filter(code__in=[p[0] for p in POLICIES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0002_stockpolicy_supplier_billing_address_supplier_code_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_wms_defaults, unseed_wms_defaults),
    ]
