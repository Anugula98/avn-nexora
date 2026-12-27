from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from audit.services import record_audit_event
from common.ratelimit import get_client_ip
from inventory import services
from inventory.models import (
    InventoryAdjustment,
    InventoryLevel,
    InventoryMovement,
    Supplier,
    Warehouse,
)
from inventory.serializers import (
    StockLevelSerializer,
    StockMovementSerializer,
    SupplierSerializer,
    WarehouseSerializer,
)
from inventory.wms_serializers import InventoryAdjustmentSerializer


class AdminWarehouseListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=WarehouseSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(WarehouseSerializer(Warehouse.objects.all(), many=True).data)

    @extend_schema(request=WarehouseSerializer, responses={201: WarehouseSerializer})
    @transaction.atomic
    def post(self, request: Request) -> Response:
        serializer = WarehouseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        wh = serializer.save()
        record_audit_event(
            action="create",
            model_name="inventory.Warehouse",
            object_id=str(wh.pk),
            actor=request.user,
            new_values={"code": wh.code, "name": wh.name},
            ip_address=get_client_ip(request),
        )
        return Response(WarehouseSerializer(wh).data, status=status.HTTP_201_CREATED)


class AdminSupplierListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=SupplierSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(SupplierSerializer(Supplier.objects.all(), many=True).data)

    @extend_schema(request=SupplierSerializer, responses={201: SupplierSerializer})
    @transaction.atomic
    def post(self, request: Request) -> Response:
        serializer = SupplierSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        supplier = serializer.save()
        record_audit_event(
            action="create",
            model_name="inventory.Supplier",
            object_id=str(supplier.pk),
            actor=request.user,
            new_values={"name": supplier.name},
            ip_address=get_client_ip(request),
        )
        return Response(SupplierSerializer(supplier).data, status=status.HTTP_201_CREATED)


class AdminStockListAdjustView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=StockLevelSerializer(many=True))
    def get(self, request: Request) -> Response:
        levels = InventoryLevel.objects.select_related("warehouse").all()
        return Response(StockLevelSerializer(levels, many=True).data)

    @extend_schema(
        request=OpenApiTypes.OBJECT,
        responses={200: StockLevelSerializer, 202: InventoryAdjustmentSerializer},
    )
    def post(self, request: Request) -> Response:
        try:
            variant_id = int(request.data["variant_id"])
            warehouse_id = int(request.data["warehouse_id"])
            quantity_delta = int(request.data["quantity_delta"])
        except (KeyError, TypeError, ValueError):
            return Response(
                {"detail": "variant_id, warehouse_id, and quantity_delta are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        warehouse = get_object_or_404(Warehouse, pk=warehouse_id)
        reorder_raw = request.data.get("reorder_threshold")
        reorder_threshold = int(reorder_raw) if reorder_raw is not None else None
        try:
            change = services.request_stock_change(
                variant_id=variant_id,
                warehouse_id=warehouse.pk,
                quantity_delta=quantity_delta,
                reorder_threshold=reorder_threshold,
                reason=str(request.data.get("reason", "Admin stock adjustment")),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        if isinstance(change, InventoryAdjustment):  # too large for one person: it waits
            return Response(
                InventoryAdjustmentSerializer(change).data, status=status.HTTP_202_ACCEPTED
            )
        return Response(StockLevelSerializer(change).data, status=status.HTTP_200_OK)


class AdminStockMovementListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=StockMovementSerializer(many=True))
    def get(self, request: Request) -> Response:
        movements = InventoryMovement.objects.select_related("warehouse").all()[:100]
        return Response(StockMovementSerializer(movements, many=True).data)
