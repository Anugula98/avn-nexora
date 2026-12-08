from __future__ import annotations

from rest_framework import serializers

from inventory.models import (
    GoodsReceipt,
    InventoryAdjustment,
    InventoryBatch,
    InventoryLevel,
    InventoryMovement,
    InventoryReservation,
    InventoryTransfer,
    PurchaseOrder,
    ReorderRule,
    SerialNumber,
    StockPolicy,
    SupplierProduct,
    WarehouseLocation,
)


class WarehouseLocationSerializer(serializers.ModelSerializer):
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = WarehouseLocation
        fields = [
            "id",
            "warehouse",
            "warehouse_code",
            "parent_location",
            "code",
            "name",
            "location_type",
            "capacity",
            "is_sellable",
            "is_active",
        ]


class StockPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = StockPolicy
        fields = "__all__"


class InventoryLevelSerializer(serializers.ModelSerializer):
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    available_to_sell = serializers.IntegerField(read_only=True)

    class Meta:
        model = InventoryLevel
        fields = [
            "id",
            "variant_id",
            "warehouse",
            "warehouse_code",
            "warehouse_location",
            "stock_policy",
            "quantity_on_hand",
            "quantity_reserved",
            "quantity_allocated",
            "quantity_damaged",
            "quantity_quarantine",
            "quantity_in_transit",
            "available_to_sell",
            "last_stock_count_at",
            "updated_at",
        ]


class InventoryBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = InventoryBatch
        fields = "__all__"


class SerialNumberSerializer(serializers.ModelSerializer):
    class Meta:
        model = SerialNumber
        fields = "__all__"


class InventoryMovementSerializer(serializers.ModelSerializer):
    class Meta:
        model = InventoryMovement
        fields = "__all__"


class InventoryReservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = InventoryReservation
        fields = "__all__"


class InventoryAdjustmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = InventoryAdjustment
        fields = "__all__"


class InventoryTransferSerializer(serializers.ModelSerializer):
    class Meta:
        model = InventoryTransfer
        fields = "__all__"


class ReorderRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReorderRule
        fields = "__all__"


class SupplierProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierProduct
        fields = "__all__"


class PurchaseOrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseOrder
        fields = "__all__"


class GoodsReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoodsReceipt
        fields = "__all__"
