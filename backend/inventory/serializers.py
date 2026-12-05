from rest_framework import serializers

from inventory.models import StockLevel, StockMovement, Supplier, Warehouse


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = ["id", "name", "code", "city", "state", "pin_code", "is_active"]


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ["id", "name", "email", "phone", "gstin", "is_active"]


class StockLevelSerializer(serializers.ModelSerializer):
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    available_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = StockLevel
        fields = [
            "id",
            "variant_id",
            "warehouse",
            "warehouse_code",
            "supplier",
            "quantity_on_hand",
            "quantity_reserved",
            "available_quantity",
            "reorder_threshold",
            "updated_at",
        ]


class StockMovementSerializer(serializers.ModelSerializer):
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "variant_id",
            "warehouse_code",
            "movement_type",
            "quantity_delta",
            "reason",
            "reference_id",
            "created_at",
        ]
