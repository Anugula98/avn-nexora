from rest_framework import serializers

from inventory.models import InventoryLevel, InventoryMovement, Supplier, Warehouse


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = [
            "id",
            "name",
            "code",
            "warehouse_type",
            "city",
            "state",
            "pin_code",
            "country_code",
            "is_default",
            "is_active",
        ]


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = [
            "id",
            "code",
            "name",
            "email",
            "phone",
            "gstin",
            "contact_person",
            "lead_time_days",
            "is_active",
        ]


class StockLevelSerializer(serializers.ModelSerializer):
    """Admin stock row. Backed by the authoritative InventoryLevel since F1; the response
    keys are unchanged from the legacy StockLevel API so existing clients keep working."""

    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    available_quantity = serializers.IntegerField(source="available_to_sell", read_only=True)
    supplier = serializers.SerializerMethodField()
    reorder_threshold = serializers.SerializerMethodField()

    class Meta:
        model = InventoryLevel
        fields = [
            "id",
            "variant_id",
            "warehouse",
            "warehouse_code",
            "warehouse_location",
            "supplier",
            "quantity_on_hand",
            "quantity_reserved",
            "quantity_allocated",
            "available_quantity",
            "reorder_threshold",
            "updated_at",
        ]

    def get_supplier(self, obj: InventoryLevel) -> int | None:
        return None

    def get_reorder_threshold(self, obj: InventoryLevel) -> int:
        from inventory.services import get_reorder_point

        return get_reorder_point(obj.variant_id, obj.warehouse_id)


class StockMovementSerializer(serializers.ModelSerializer):
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    quantity_delta = serializers.IntegerField(source="quantity", read_only=True)
    reason = serializers.CharField(source="notes", read_only=True)

    class Meta:
        model = InventoryMovement
        fields = [
            "id",
            "variant_id",
            "warehouse_code",
            "movement_type",
            "quantity_delta",
            "reason",
            "reference_type",
            "reference_id",
            "created_at",
        ]
