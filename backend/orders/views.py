from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from orders import services
from orders.models import Order
from orders.serializers import OrderSerializer


class OrderDetailLookupView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request, order_number: str) -> Response:
        email = str(request.query_params.get("email", ""))
        token = str(request.query_params.get("token", ""))
        order = services.get_order_for_lookup(
            order_number=order_number,
            user=request.user,
            email=email,
            token=token,
        )
        if order is None:
            return Response(
                {"detail": "Order not found or access denied."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(OrderSerializer(order).data)


class OrderCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request, order_number: str) -> Response:
        order = get_object_or_404(Order, order_number=order_number, user_id=request.user.pk)
        try:
            updated = services.cancel_order(
                order.pk,
                actor=request.user,
                reason=str(request.data.get("reason", "Customer requested cancellation")),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderSerializer(updated).data)


class AdminOrderTransitionView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    def post(self, request: Request, order_id: int) -> Response:
        to_status = str(request.data.get("to_status", "")).strip()
        if not to_status:
            return Response(
                {"detail": "to_status is required."}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            updated = services.transition(
                order_id,
                to_status,
                actor=request.user,
                reason=str(request.data.get("reason", "")),
            )
        except Order.DoesNotExist:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderSerializer(updated).data)
