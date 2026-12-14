from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from orders.models import Order
from returns import services
from returns.models import ReturnRequest


class ReturnLineInput(serializers.Serializer):
    variant_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=10000)


class ReturnRequestInput(serializers.Serializer):
    order_id = serializers.IntegerField(min_value=1)
    items = ReturnLineInput(  # type: ignore[call-arg]
        many=True, allow_empty=False, max_length=50
    )
    reason = serializers.CharField(max_length=255)
    photo_urls = serializers.ListField(
        child=serializers.URLField(max_length=500), max_length=5, default=list,
    )


class CustomerReturnSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    order_id = serializers.IntegerField()
    status = serializers.CharField()
    return_awb = serializers.CharField(allow_blank=True)
    refund_amount_inr = serializers.DecimalField(max_digits=12, decimal_places=2)


class CreatedReturnSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.CharField()
    order_id = serializers.IntegerField()


class ReturnRequestCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=CustomerReturnSerializer(many=True))
    def get(self, request: Request) -> Response:
        rows = ReturnRequest.objects.filter(user_id=request.user.pk)
        return Response(
            [
                {
                    "id": r.pk,
                    "order_id": r.order_id,
                    "status": r.status,
                    "return_awb": r.return_awb,
                    "refund_amount_inr": str(r.refund_amount_inr),
                }
                for r in rows
            ]
        )

    @extend_schema(request=ReturnRequestInput, responses={201: CreatedReturnSerializer})
    @transaction.atomic
    def post(self, request: Request) -> Response:
        serializer = ReturnRequestInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        order = (
            Order.objects.select_for_update()
            .filter(pk=data["order_id"], user_id=request.user.pk)
            .first()
        )
        if order is None:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
        quantities: dict[int | None, int] = {}
        for line in order.lines.all():
            quantities[line.variant_id] = quantities.get(line.variant_id, 0) + line.quantity
        for item in data["items"]:
            variant_id = item["variant_id"]
            remaining = quantities.get(variant_id, 0) - item["quantity"]
            if remaining < 0:
                return Response(
                    {"detail": "A return quantity exceeds the quantity purchased."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            quantities[variant_id] = remaining
        if ReturnRequest.objects.filter(
            order_id=order.pk, status=ReturnRequest.STATUS_REQUESTED
        ).exists():
            return Response(
                {"detail": "This order already has a pending return."},
                status=status.HTTP_409_CONFLICT,
            )
        try:
            req = services.create_return_request(**data)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {"id": req.pk, "status": req.status, "order_id": req.order_id},
            status=status.HTTP_201_CREATED,
        )


class AdminReturnApproveView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request, return_id: int) -> Response:
        try:
            req = services.approve_return_request(return_id=return_id, actor=request.user)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"id": req.pk, "status": req.status, "return_awb": req.return_awb})


class AdminReturnInspectView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_finance"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request, return_id: int) -> Response:
        decision = str(request.data.get("decision", "")).strip()
        try:
            amount = Decimal(str(request.data.get("refund_amount_inr", "0.00")))
        except InvalidOperation:
            return Response(
                {"detail": "Invalid refund_amount_inr."}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            req = services.inspect_and_decide_return(
                return_id=return_id,
                decision=decision,
                refund_amount_inr=amount,
                restock_approved=bool(request.data.get("restock_approved", False)),
                notes=str(request.data.get("notes", "")),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "id": req.pk,
                "status": req.status,
                "refund_amount_inr": str(req.refund_amount_inr),
                "restock_approved": req.restock_approved,
            }
        )


class WarrantyRegisterView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        try:
            order_id = int(request.data["order_id"])
            variant_id = int(request.data["variant_id"])
            serial = str(request.data["serial_number"])
        except (KeyError, TypeError, ValueError):
            return Response(
                {"detail": "order_id, variant_id, and serial_number are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reg = services.register_warranty(
            order_id=order_id,
            variant_id=variant_id,
            serial_number=serial,
            customer_email=getattr(request.user, "email", ""),
            user_id=request.user.pk,
            warranty_months=int(request.data.get("warranty_months", 12)),
        )
        return Response(
            {
                "id": reg.pk,
                "serial_number": reg.serial_number,
                "expires_at": reg.expires_at.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )


class WarrantyClaimView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        serial = str(request.data.get("serial_number", "")).strip()
        issue = str(request.data.get("issue_description", "")).strip()
        if not serial or not issue:
            return Response(
                {"detail": "serial_number and issue_description are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            claim = services.file_warranty_claim(serial_number=serial, issue_description=issue)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"id": claim.pk, "status": claim.status}, status=status.HTTP_201_CREATED)
