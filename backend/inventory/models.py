from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from common import db_constraints as dbc


class Warehouse(models.Model):
    TYPE_WAREHOUSE = "warehouse"
    TYPE_RETAIL_STORE = "retail_store"
    TYPE_MANUFACTURING = "manufacturing_facility"
    TYPE_FULFILLMENT = "fulfillment_centre"
    WAREHOUSE_TYPES = [
        (TYPE_WAREHOUSE, "Warehouse"),
        (TYPE_RETAIL_STORE, "Retail Store"),
        (TYPE_MANUFACTURING, "Manufacturing Facility"),
        (TYPE_FULFILLMENT, "Fulfillment Centre"),
    ]

    name = models.CharField(max_length=120)
    code = models.CharField(max_length=32, unique=True)
    warehouse_type = models.CharField(
        max_length=32, choices=WAREHOUSE_TYPES, default=TYPE_WAREHOUSE
    )
    address = models.TextField(blank=True, default="")
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pin_code = models.CharField(max_length=6)
    postal_code = models.CharField(max_length=12, blank=True, default="")
    country_code = models.CharField(max_length=2, default="IN")
    contact_name = models.CharField(max_length=120, blank=True, default="")
    contact_number = models.CharField(max_length=24, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    is_default = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "warehouses"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Supplier(models.Model):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_SUSPENDED = "suspended"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_SUSPENDED, "Suspended"),
    ]

    code = models.SlugField(max_length=40, blank=True, default="", db_index=True)
    name = models.CharField(max_length=150)
    legal_name = models.CharField(max_length=200, blank=True, default="")
    contact_person = models.CharField(max_length=120, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    gstin = models.CharField(max_length=15, blank=True, default="")
    billing_address = models.TextField(blank=True, default="")
    shipping_address = models.TextField(blank=True, default="")
    payment_terms = models.CharField(max_length=100, blank=True, default="")
    lead_time_days = models.PositiveIntegerField(default=7)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "suppliers"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class _FrozenQuerySet(models.QuerySet[Any]):
    """Bulk writes skip save() and delete(), so they are refused here as well."""

    def _refuse(self, *args: Any, **kwargs: Any) -> Any:
        raise PermissionError(f"{self.model.__name__} is a frozen legacy table.")

    update = bulk_create = bulk_update = delete = _refuse


class _FrozenLegacyStockModel(models.Model):
    """Legacy stock tables, frozen by F1 schema hardening (inventory migration 0005).

    InventoryLevel / InventoryReservation / InventoryMovement are the single source of
    truth for stock. Existing rows were copied there by a data migration; these tables are
    kept read-only for audit until the project owner approves dropping them.

    Only the files in LEGACY_STOCK_FILES (inventory/tests/test_stock_reconciliation.py) may
    mention these models.
    """

    objects = _FrozenQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args: Any, **kwargs: Any) -> None:
        raise PermissionError(
            f"{type(self).__name__} is a frozen legacy table; write InventoryLevel instead."
        )

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError(f"{type(self).__name__} is a frozen legacy table.")


class StockLevel(_FrozenLegacyStockModel):
    variant_id = models.PositiveBigIntegerField(db_index=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="stock_levels")
    supplier = models.ForeignKey(
        Supplier, null=True, blank=True, on_delete=models.SET_NULL, related_name="stock_levels"
    )
    quantity_on_hand = models.PositiveIntegerField(default=0)
    quantity_reserved = models.PositiveIntegerField(default=0)
    reorder_threshold = models.PositiveIntegerField(default=5)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("variant_id", "warehouse")]
        ordering = ["variant_id", "warehouse_id"]

    @property
    def available_quantity(self) -> int:
        return max(0, self.quantity_on_hand - self.quantity_reserved)

    def __str__(self) -> str:
        return f"variant={self.variant_id}@{self.warehouse.code}: avail={self.available_quantity}"


class StockMovement(_FrozenLegacyStockModel):
    TYPE_RESTOCK = "restock"
    TYPE_RESERVE = "reserve"
    TYPE_RELEASE = "release"
    TYPE_ADJUSTMENT = "adjustment"
    TYPE_SALE = "sale"

    MOVEMENT_TYPES = [
        (TYPE_RESTOCK, "Restock"),
        (TYPE_RESERVE, "Reserve"),
        (TYPE_RELEASE, "Release"),
        (TYPE_ADJUSTMENT, "Adjustment"),
        (TYPE_SALE, "Sale"),
    ]

    variant_id = models.PositiveBigIntegerField(db_index=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="movements")
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPES)
    quantity_delta = models.IntegerField()
    reason = models.CharField(max_length=255, blank=True, default="")
    reference_id = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class StockReservation(_FrozenLegacyStockModel):
    STATUS_ACTIVE = "active"
    STATUS_RELEASED = "released"
    STATUS_CONSUMED = "consumed"

    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Active"),
        (STATUS_RELEASED, "Released"),
        (STATUS_CONSUMED, "Consumed"),
    ]

    variant_id = models.PositiveBigIntegerField(db_index=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="reservations")
    owner_key = models.CharField(max_length=128, db_index=True)
    quantity = models.PositiveIntegerField()
    expires_at = models.DateTimeField(db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class WarehouseLocation(models.Model):
    TYPE_ZONE = "zone"
    TYPE_RACK = "rack"
    TYPE_SHELF = "shelf"
    TYPE_BIN = "bin"
    TYPE_RECEIVING = "receiving"
    TYPE_PACKING = "packing"
    TYPE_QUARANTINE = "quarantine"
    TYPE_DAMAGED = "damaged"
    LOCATION_TYPES = [
        (TYPE_ZONE, "Zone"),
        (TYPE_RACK, "Rack"),
        (TYPE_SHELF, "Shelf"),
        (TYPE_BIN, "Bin"),
        (TYPE_RECEIVING, "Receiving"),
        (TYPE_PACKING, "Packing"),
        (TYPE_QUARANTINE, "Quarantine"),
        (TYPE_DAMAGED, "Damaged"),
    ]

    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="locations")
    parent_location = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children"
    )
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=120)
    location_type = models.CharField(max_length=20, choices=LOCATION_TYPES, default=TYPE_ZONE)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    is_sellable = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "warehouse_locations"
        unique_together = [("warehouse", "code")]
        ordering = ["warehouse__code", "code"]

    def __str__(self) -> str:
        return f"{self.warehouse.code}:{self.code} - {self.name}"


class StockPolicy(models.Model):
    FULFILLMENT_READY = "ready_stock"
    FULFILLMENT_MTO = "made_to_order"
    FULFILLMENT_DROPSHIP = "dropshipping"
    FULFILLMENT_PREORDER = "preorder"
    FULFILLMENT_SERVICE = "service"
    FULFILLMENT_METHODS = [
        (FULFILLMENT_READY, "Ready Stock"),
        (FULFILLMENT_MTO, "Made to Order"),
        (FULFILLMENT_DROPSHIP, "Dropshipping"),
        (FULFILLMENT_PREORDER, "Preorder"),
        (FULFILLMENT_SERVICE, "Service / Capacity"),
    ]

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    tracking_method = models.CharField(max_length=40, default="unit")
    fulfillment_method = models.CharField(
        max_length=24, choices=FULFILLMENT_METHODS, default=FULFILLMENT_READY
    )
    allow_backorder = models.BooleanField(default=False)
    allow_preorder = models.BooleanField(default=False)
    reservation_enabled = models.BooleanField(default=True)
    batch_tracking_enabled = models.BooleanField(default=False)
    serial_tracking_enabled = models.BooleanField(default=False)
    expiry_tracking_enabled = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "stock_policies"
        ordering = ["code"]
        verbose_name_plural = "Stock policies"

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class InventoryLevel(models.Model):
    variant_id = models.PositiveBigIntegerField(db_index=True)
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name="inventory_levels"
    )
    warehouse_location = models.ForeignKey(
        WarehouseLocation, null=True, blank=True, on_delete=models.SET_NULL
    )
    stock_policy = models.ForeignKey(
        StockPolicy, null=True, blank=True, on_delete=models.SET_NULL
    )
    quantity_on_hand = models.PositiveIntegerField(default=0)
    quantity_reserved = models.PositiveIntegerField(default=0)
    quantity_allocated = models.PositiveIntegerField(default=0)
    quantity_damaged = models.PositiveIntegerField(default=0)
    quantity_quarantine = models.PositiveIntegerField(default=0)
    quantity_in_transit = models.PositiveIntegerField(default=0)
    last_stock_count_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "inventory_levels"
        unique_together = [("variant_id", "warehouse", "warehouse_location")]
        ordering = ["variant_id", "warehouse_id"]
        constraints = [
            # unique_together above does not cover NULL locations (NULL != NULL in SQL),
            # so the warehouse-level row needs its own partial unique index.
            models.UniqueConstraint(
                fields=["variant_id", "warehouse"],
                condition=models.Q(warehouse_location__isnull=True),
                name="invlevel_one_unlocated_row_per_wh",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    quantity_reserved__lte=models.F("quantity_on_hand")
                    - models.F("quantity_allocated")
                ),
                name="invlevel_reserved_alloc_lte_on_hand",
            ),
        ]

    @property
    def available_to_sell(self) -> int:
        blocked = (
            self.quantity_reserved
            + self.quantity_allocated
            + self.quantity_damaged
            + self.quantity_quarantine
        )
        return max(0, self.quantity_on_hand - blocked)

    def clean(self) -> None:
        if (
            self.quantity_reserved + self.quantity_allocated
            > self.quantity_on_hand
        ):
            raise ValidationError("Reserved + allocated quantity cannot exceed quantity_on_hand.")

    def __str__(self) -> str:
        return f"var={self.variant_id}@{self.warehouse.code}: ats={self.available_to_sell}"


class InventoryBatch(models.Model):
    QUALITY_APPROVED = "approved"
    QUALITY_QUARANTINE = "quarantine"
    QUALITY_EXPIRED = "expired"
    QUALITY_DAMAGED = "damaged"
    QUALITY_STATUSES = [
        (QUALITY_APPROVED, "Approved"),
        (QUALITY_QUARANTINE, "Quarantine"),
        (QUALITY_EXPIRED, "Expired"),
        (QUALITY_DAMAGED, "Damaged"),
    ]

    variant_id = models.PositiveBigIntegerField(db_index=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="batches")
    warehouse_location = models.ForeignKey(
        WarehouseLocation, null=True, blank=True, on_delete=models.SET_NULL
    )
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.SET_NULL)
    batch_number = models.CharField(max_length=80)
    manufacturing_date = models.DateField(null=True, blank=True)
    received_date = models.DateField(default=timezone.localdate)
    expiry_date = models.DateField(null=True, blank=True, db_index=True)
    quantity = models.PositiveIntegerField(default=0)
    quality_status = models.CharField(
        max_length=20, choices=QUALITY_STATUSES, default=QUALITY_APPROVED, db_index=True
    )
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "inventory_batches"
        unique_together = [("variant_id", "warehouse", "batch_number")]
        ordering = ["expiry_date", "received_date"]
        verbose_name_plural = "Inventory batches"
        constraints = [
            *dbc.non_negative("invbatch", "unit_cost"),
        ]

    def __str__(self) -> str:
        return f"{self.batch_number} (var={self.variant_id})"


class SerialNumber(models.Model):
    STATUS_IN_STOCK = "in_stock"
    STATUS_RESERVED = "reserved"
    STATUS_ALLOCATED = "allocated"
    STATUS_SHIPPED = "shipped"
    STATUS_RETURNED = "returned"
    STATUS_DAMAGED = "damaged"
    STATUS_CHOICES = [
        (STATUS_IN_STOCK, "In Stock"),
        (STATUS_RESERVED, "Reserved"),
        (STATUS_ALLOCATED, "Allocated"),
        (STATUS_SHIPPED, "Shipped"),
        (STATUS_RETURNED, "Returned"),
        (STATUS_DAMAGED, "Damaged"),
    ]

    variant_id = models.PositiveBigIntegerField(db_index=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="serials")
    warehouse_location = models.ForeignKey(
        WarehouseLocation, null=True, blank=True, on_delete=models.SET_NULL
    )
    serial_number = models.CharField(max_length=120)
    batch = models.ForeignKey(InventoryBatch, null=True, blank=True, on_delete=models.SET_NULL)
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.SET_NULL)
    purchase_order = models.ForeignKey(
        "PurchaseOrder", null=True, blank=True, on_delete=models.SET_NULL
    )
    warranty_start_date = models.DateField(null=True, blank=True)
    warranty_end_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_IN_STOCK, db_index=True
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "serial_numbers"
        unique_together = [("variant_id", "serial_number")]
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"SN {self.serial_number} (var={self.variant_id})"


#: Cart holds: recorded as movements, but on-hand stock does not change.
NON_LEDGER_TYPES = ("reservation", "reservation_release")


class InventoryMovement(models.Model):
    MOVEMENT_TYPES = [
        ("opening_stock", "Opening Stock"),
        ("purchase_receipt", "Purchase Receipt"),
        ("sales_shipment", "Sales Shipment"),
        ("customer_return", "Customer Return"),
        ("supplier_return", "Supplier Return"),
        ("adjustment_in", "Adjustment In"),
        ("adjustment_out", "Adjustment Out"),
        ("transfer_out", "Transfer Out"),
        ("transfer_in", "Transfer In"),
        ("damage", "Damage"),
        ("quarantine", "Quarantine"),
        ("quarantine_release", "Quarantine Release"),
        ("manufacturing_consumption", "Manufacturing Consumption"),
        ("manufacturing_output", "Manufacturing Output"),
        ("reservation", "Reservation"),
        ("reservation_release", "Reservation Release"),
        ("allocation", "Allocation"),
        ("sale", "Sale (order committed)"),
        ("sale_cancel", "Sale Cancelled (restocked)"),
    ]

    variant_id = models.PositiveBigIntegerField(db_index=True)
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name="inventory_movements"
    )
    warehouse_location = models.ForeignKey(
        WarehouseLocation, null=True, blank=True, on_delete=models.SET_NULL
    )
    batch = models.ForeignKey(InventoryBatch, null=True, blank=True, on_delete=models.SET_NULL)
    serial_number = models.ForeignKey(
        SerialNumber, null=True, blank=True, on_delete=models.SET_NULL
    )
    movement_type = models.CharField(max_length=32, choices=MOVEMENT_TYPES, db_index=True)
    quantity = models.IntegerField()
    source_reference = models.CharField(max_length=120, blank=True, default="")
    destination_reference = models.CharField(max_length=120, blank=True, default="")
    reference_type = models.CharField(max_length=64, blank=True, default="")
    reference_id = models.CharField(max_length=100, blank=True, default="")
    idempotency_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True, default="")
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False, db_index=True)

    class Meta:
        db_table = "inventory_movements"
        ordering = ["-created_at", "-id"]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise PermissionError("InventoryMovement ledger entries are immutable.")
        from events.models import EventType
        from events.services import emit

        # Here and not in each service: every stock change writes exactly one movement.
        with transaction.atomic():
            super().save(*args, **kwargs)
            if self.movement_type not in NON_LEDGER_TYPES:
                emit(
                    EventType.STOCK_MOVED,
                    self,
                    {
                        "variant_id": self.variant_id,
                        "warehouse_id": self.warehouse_id,
                        "movement_type": self.movement_type,
                        "quantity": self.quantity,
                        "reference_type": self.reference_type,
                    },
                    actor=self.performed_by,
                )

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("InventoryMovement ledger entries cannot be deleted.")


class InventoryReservation(models.Model):
    STATUS_ACTIVE = "active"
    STATUS_ALLOCATED = "allocated"
    STATUS_RELEASED = "released"
    STATUS_EXPIRED = "expired"
    STATUS_CONSUMED = "consumed"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Active"),
        (STATUS_ALLOCATED, "Allocated"),
        (STATUS_RELEASED, "Released"),
        (STATUS_EXPIRED, "Expired"),
        (STATUS_CONSUMED, "Consumed by order"),
    ]

    variant_id = models.PositiveBigIntegerField(db_index=True)
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name="inventory_reservations"
    )
    # The exact stock row whose quantity_reserved this reservation holds.
    inventory_level = models.ForeignKey(
        "InventoryLevel",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reservations",
    )
    # Cart owner ("user:<id>" or "session:<key>") for storefront reservations.
    owner_key = models.CharField(max_length=128, blank=True, default="", db_index=True)
    cart_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    order_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    quantity = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE, db_index=True
    )
    reserved_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(db_index=True)
    released_at = models.DateTimeField(null=True, blank=True)
    idempotency_key = models.CharField(max_length=120, unique=True, null=True, blank=True)

    class Meta:
        db_table = "inventory_reservations"
        ordering = ["-reserved_at"]


class InventoryAdjustment(models.Model):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    variant_id = models.PositiveBigIntegerField(db_index=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE)
    warehouse_location = models.ForeignKey(
        WarehouseLocation, null=True, blank=True, on_delete=models.SET_NULL
    )
    batch = models.ForeignKey(InventoryBatch, null=True, blank=True, on_delete=models.SET_NULL)
    adjustment_type = models.CharField(max_length=24, default="adjustment_in")
    quantity = models.IntegerField()
    reason = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="requested_adjustments",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_adjustments",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "inventory_adjustments"
        ordering = ["-created_at"]


class InventoryTransfer(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_IN_TRANSIT = "in_transit"
    STATUS_RECEIVED = "received"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_IN_TRANSIT, "In Transit"),
        (STATUS_RECEIVED, "Received"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    transfer_number = models.CharField(max_length=40, unique=True)
    source_warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name="outgoing_transfers"
    )
    destination_warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name="incoming_transfers"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="requested_transfers",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_transfers",
    )
    dispatched_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "inventory_transfers"
        ordering = ["-created_at"]


class InventoryTransferItem(models.Model):
    inventory_transfer = models.ForeignKey(
        InventoryTransfer, on_delete=models.CASCADE, related_name="items"
    )
    variant_id = models.PositiveBigIntegerField(db_index=True)
    batch = models.ForeignKey(InventoryBatch, null=True, blank=True, on_delete=models.SET_NULL)
    requested_quantity = models.PositiveIntegerField()
    dispatched_quantity = models.PositiveIntegerField(default=0)
    received_quantity = models.PositiveIntegerField(default=0)
    damaged_quantity = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "inventory_transfer_items"


class ReorderRule(models.Model):
    variant_id = models.PositiveBigIntegerField(db_index=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="reorder_rules")
    minimum_stock = models.PositiveIntegerField(default=0)
    maximum_stock = models.PositiveIntegerField(default=100)
    reorder_point = models.PositiveIntegerField(default=5)
    reorder_quantity = models.PositiveIntegerField(default=10)
    safety_stock = models.PositiveIntegerField(default=2)
    lead_time_days = models.PositiveIntegerField(default=7)
    preferred_supplier = models.ForeignKey(
        Supplier, null=True, blank=True, on_delete=models.SET_NULL
    )
    auto_replenishment_enabled = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "reorder_rules"
        unique_together = [("variant_id", "warehouse")]


class SupplierProduct(models.Model):
    supplier = models.ForeignKey(
        Supplier, on_delete=models.CASCADE, related_name="supplier_products"
    )
    variant_id = models.PositiveBigIntegerField(db_index=True)
    supplier_sku = models.CharField(max_length=80, blank=True, default="")
    procurement_price = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    currency_code = models.CharField(max_length=8, default="INR")
    minimum_order_quantity = models.PositiveIntegerField(default=1)
    lead_time_days = models.PositiveIntegerField(default=7)
    is_preferred = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "supplier_products"
        unique_together = [("supplier", "variant_id")]
        constraints = [
            *dbc.non_negative("supprod", "procurement_price"),
        ]


class PurchaseOrder(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_APPROVED = "approved"
    STATUS_PARTIALLY_RECEIVED = "partially_received"
    STATUS_RECEIVED = "received"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_PARTIALLY_RECEIVED, "Partially Received"),
        (STATUS_RECEIVED, "Received"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    purchase_order_number = models.CharField(max_length=40, unique=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchase_orders")
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT)
    currency_code = models.CharField(max_length=8, default="INR")
    order_date = models.DateField(default=timezone.localdate)
    expected_delivery_date = models.DateField(null=True, blank=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    shipping_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="requested_pos",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_pos",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "purchase_orders"
        ordering = ["-created_at"]
        constraints = [
            *dbc.non_negative("invpo", "subtotal", "tax_amount", "shipping_amount", "total_amount"),
        ]


class PurchaseOrderItem(models.Model):
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="items"
    )
    variant_id = models.PositiveBigIntegerField(db_index=True)
    ordered_quantity = models.PositiveIntegerField()
    received_quantity = models.PositiveIntegerField(default=0)
    rejected_quantity = models.PositiveIntegerField(default=0)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        db_table = "purchase_order_items"
        constraints = [
            *dbc.non_negative("invpoitem", "unit_cost", "tax_amount", "total_amount"),
            *dbc.positive("invpoitem", "ordered_quantity"),
            dbc.lte("invpoitem", "received_quantity", "ordered_quantity"),
        ]


class GoodsReceipt(models.Model):
    STATUS_PENDING_QC = "pending_qc"
    STATUS_ACCEPTED = "accepted"
    STATUS_PARTIAL = "partial"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING_QC, "Pending QC"),
        (STATUS_ACCEPTED, "Accepted"),
        (STATUS_PARTIAL, "Partial"),
        (STATUS_REJECTED, "Rejected"),
    ]

    receipt_number = models.CharField(max_length=40, unique=True)
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="goods_receipts"
    )
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT)
    supplier_invoice_number = models.CharField(max_length=80, blank=True, default="")
    received_date = models.DateField(default=timezone.localdate)
    quality_status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_ACCEPTED
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ACCEPTED)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )

    class Meta:
        db_table = "goods_receipts"
        ordering = ["-received_date", "-id"]


class GoodsReceiptItem(models.Model):
    goods_receipt = models.ForeignKey(
        GoodsReceipt, on_delete=models.CASCADE, related_name="items"
    )
    purchase_order_item = models.ForeignKey(PurchaseOrderItem, on_delete=models.PROTECT)
    variant_id = models.PositiveBigIntegerField(db_index=True)
    batch = models.ForeignKey(InventoryBatch, null=True, blank=True, on_delete=models.SET_NULL)
    received_quantity = models.PositiveIntegerField()
    accepted_quantity = models.PositiveIntegerField()
    rejected_quantity = models.PositiveIntegerField(default=0)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        db_table = "goods_receipt_items"
        constraints = [
            *dbc.non_negative("grnitem", "unit_cost"),
            dbc.lte("grnitem", "accepted_quantity", "received_quantity"),
        ]
