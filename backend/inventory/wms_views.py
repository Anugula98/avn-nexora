from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from inventory import wms_services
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
from inventory.wms_serializers import (
    GoodsReceiptSerializer,
    InventoryAdjustmentSerializer,
    InventoryBatchSerializer,
    InventoryLevelSerializer,
    InventoryMovementSerializer,
    InventoryReservationSerializer,
    InventoryTransferSerializer,
    PurchaseOrderSerializer,
    ReorderRuleSerializer,
    SerialNumberSerializer,
    StockPolicySerializer,
    SupplierProductSerializer,
    WarehouseLocationSerializer,
)


class PublicStockAvailabilityView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, variant_id: int) -> Response:
        levels = InventoryLevel.objects.filter(variant_id=variant_id, warehouse__is_active=True)
        total_ats = sum(lv.available_to_sell for lv in levels)
        return Response(
            {
                "variant_id": variant_id,
                "in_stock": total_ats > 0,
                "status": "in_stock" if total_ats > 0 else "out_of_stock",
            }
        )


class AdminWarehouseLocationListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=WarehouseLocationSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = WarehouseLocation.objects.select_related("warehouse").all()
        return Response(WarehouseLocationSerializer(qs, many=True).data)

    @extend_schema(
        request=WarehouseLocationSerializer, responses={201: WarehouseLocationSerializer}
    )
    def post(self, request: Request) -> Response:
        ser = WarehouseLocationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(WarehouseLocationSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminStockPolicyListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=StockPolicySerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(StockPolicySerializer(StockPolicy.objects.all(), many=True).data)

    @extend_schema(request=StockPolicySerializer, responses={201: StockPolicySerializer})
    def post(self, request: Request) -> Response:
        ser = StockPolicySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(StockPolicySerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminInventoryLevelListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=InventoryLevelSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = InventoryLevel.objects.select_related("warehouse", "warehouse_location").all()
        return Response(InventoryLevelSerializer(qs, many=True).data)


class AdminInventoryBatchListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=InventoryBatchSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(InventoryBatchSerializer(InventoryBatch.objects.all(), many=True).data)

    @extend_schema(request=InventoryBatchSerializer, responses={201: InventoryBatchSerializer})
    def post(self, request: Request) -> Response:
        ser = InventoryBatchSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(InventoryBatchSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminSerialNumberListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=SerialNumberSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(SerialNumberSerializer(SerialNumber.objects.all(), many=True).data)

    @extend_schema(request=SerialNumberSerializer, responses={201: SerialNumberSerializer})
    def post(self, request: Request) -> Response:
        ser = SerialNumberSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(SerialNumberSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminInventoryMovementListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=InventoryMovementSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            InventoryMovementSerializer(InventoryMovement.objects.all()[:200], many=True).data
        )


class AdminInventoryReservationListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=InventoryReservationSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            InventoryReservationSerializer(InventoryReservation.objects.all()[:200], many=True).data
        )


class AdminInventoryAdjustmentListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=InventoryAdjustmentSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            InventoryAdjustmentSerializer(InventoryAdjustment.objects.all(), many=True).data
        )

    @extend_schema(
        request=InventoryAdjustmentSerializer, responses={201: InventoryAdjustmentSerializer}
    )
    def post(self, request: Request) -> Response:
        ser = InventoryAdjustmentSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save(requested_by=request.user)
        return Response(InventoryAdjustmentSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminInventoryAdjustmentApproveView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=InventoryAdjustmentSerializer)
    def post(self, request: Request, adj_id: int) -> Response:
        adj = get_object_or_404(InventoryAdjustment, pk=adj_id)
        try:
            updated = wms_services.approve_adjustment(adj, actor=request.user)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(InventoryAdjustmentSerializer(updated).data)


class AdminInventoryTransferListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=InventoryTransferSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            InventoryTransferSerializer(InventoryTransfer.objects.all(), many=True).data
        )


class AdminReorderRuleListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=ReorderRuleSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(ReorderRuleSerializer(ReorderRule.objects.all(), many=True).data)

    @extend_schema(request=ReorderRuleSerializer, responses={201: ReorderRuleSerializer})
    def post(self, request: Request) -> Response:
        ser = ReorderRuleSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(ReorderRuleSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminSupplierProductListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=SupplierProductSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(SupplierProductSerializer(SupplierProduct.objects.all(), many=True).data)

    @extend_schema(request=SupplierProductSerializer, responses={201: SupplierProductSerializer})
    def post(self, request: Request) -> Response:
        ser = SupplierProductSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(SupplierProductSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminPurchaseOrderListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=PurchaseOrderSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(PurchaseOrderSerializer(PurchaseOrder.objects.all(), many=True).data)


class AdminGoodsReceiptListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=GoodsReceiptSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(GoodsReceiptSerializer(GoodsReceipt.objects.all(), many=True).data)


class AdminInventoryReportView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_inventory"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(wms_services.get_inventory_reports())
