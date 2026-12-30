from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from cart.services import get_cart_summary, get_or_create_cart
from orders import services
from orders.models import Order
from orders.serializers import (
    AdminOrderUpdateSerializer,
    DeliveryAddressSerializer,
    OrderDetailSerializer,
    OrderSerializer,
    ReturnedToCartSerializer,
    UnpaidOrderSerializer,
)


class CustomerOrderListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OrderSerializer(many=True))
    def get(self, request: Request) -> Response:
        orders = (
            Order.objects.filter(user_id=request.user.pk)
            .select_related("shipping_address", "channel", "seller")
            .prefetch_related("lines__variant__product__media_links__media_asset", "status_history")
        )
        return Response(OrderSerializer(orders, many=True).data)


class AdminOrderListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(
        parameters=[OpenApiParameter("channel", str, description="Sales channel code")],
        responses=OrderSerializer(many=True),
    )
    def get(self, request: Request) -> Response:
        qs = (
            Order.objects.select_related("shipping_address", "channel", "seller")
            .prefetch_related("lines__variant__product__media_links__media_asset", "status_history")
            .all()
        )
        if status_filter := str(request.query_params.get("status", "")).strip():
            qs = qs.filter(status=status_filter)
        if channel := str(request.query_params.get("channel", "")).strip():
            qs = qs.filter(channel__code=channel)
        if q := str(request.query_params.get("q", "")).strip():
            qs = qs.filter(
                Q(order_number__icontains=q)
                | Q(customer_email__icontains=q)
                | Q(customer_name__icontains=q)
            )
        return Response(OrderSerializer(qs[:100], many=True).data)


def _unpaid_order(request: Request) -> Order | None:
    return services.get_unpaid_order(
        user=request.user, order_number=str(request.session.get(services.UNPAID_ORDER_KEY, ""))
    )


class UnpaidOrderView(APIView):
    """The order that this visitor placed but has not paid, for the cart page."""

    permission_classes = [AllowAny]

    @extend_schema(responses=UnpaidOrderSerializer)
    def get(self, request: Request) -> Response:
        order = _unpaid_order(request)
        return Response(
            {"order": OrderDetailSerializer(order).data if order else None},
            headers={"Cache-Control": "private, no-store"},
        )


class UnpaidOrderToCartView(APIView):
    """Cancels the unpaid order and puts its products back in the cart."""

    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=ReturnedToCartSerializer)
    def post(self, request: Request) -> Response:
        order = _unpaid_order(request)
        # The number says which order the customer saw: another tab may have placed a new one.
        if order is None or order.order_number != str(request.data.get("order_number", "")):
            return Response(
                {"detail": "This order no longer waits for payment, so it was not changed."},
                status=status.HTTP_409_CONFLICT,
            )
        cart = get_or_create_cart(request._request)
        try:
            missed = services.return_order_to_cart(
                order_id=order.pk, cart=cart, actor=request.user
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_409_CONFLICT)
        return Response({"cart": get_cart_summary(cart), "missed": missed})


class OrderDetailLookupView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OrderDetailSerializer)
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
        return Response(OrderDetailSerializer(order).data)


class OrderCancelView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OrderSerializer)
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


class OrderAddressView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=DeliveryAddressSerializer, responses=OrderDetailSerializer)
    def put(self, request: Request, order_number: str) -> Response:
        order = get_object_or_404(
            Order.objects.select_related("shipping_address"),
            order_number=order_number,
            user_id=request.user.pk,
            shipping_address__isnull=False,
        )
        serializer = DeliveryAddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = services.change_delivery_address(
                order=order, address=serializer.validated_data, actor=request.user
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderDetailSerializer(updated).data)


class AdminOrderTransitionView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OrderSerializer)
    def post(self, request: Request, order_id: int) -> Response:
        to_status = str(request.data.get("to_status", "")).strip()
        if not to_status:
            return Response(
                {"detail": "to_status is required."}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            reason = str(request.data.get("reason", ""))
            if to_status == Order.STATUS_CANCELLED:  # also restores stock and refunds
                updated = services.cancel_order(order_id, actor=request.user, reason=reason)
            else:
                updated = services.transition(
                    order_id, to_status, actor=request.user, reason=reason
                )
        except Order.DoesNotExist:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderSerializer(updated).data)


class AdminOrderDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(responses=OrderSerializer)
    def get(self, request: Request, order_id: int) -> Response:
        order = get_object_or_404(
            Order.objects.select_related("shipping_address", "channel", "seller").prefetch_related(
                "lines__variant__product__media_links__media_asset", "status_history"
            ),
            pk=order_id,
        )
        return Response(OrderSerializer(order).data)

    @extend_schema(request=AdminOrderUpdateSerializer, responses=OrderSerializer)
    def patch(self, request: Request, order_id: int) -> Response:
        serializer = AdminOrderUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = services.update_order_details(
                order_id=order_id,
                data=serializer.validated_data,
                actor=request.user,
            )
        except Order.DoesNotExist:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderSerializer(updated).data)
