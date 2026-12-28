from __future__ import annotations

import hmac
import os

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from common import counters
from orders.models import Order
from orders.services import get_order_for_lookup
from shipping import services
from shipping.serializers import DeliveryEstimateSerializer, OrderTrackingSerializer


class AdminShipmentCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        try:
            order_id = int(request.data["order_id"])
        except (KeyError, TypeError, ValueError):
            return Response({"detail": "order_id is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            shipment = services.create_shipment_for_order(
                order_id=order_id,
                warehouse_id=int(request.data.get("warehouse_id", 1)),
                weight_grams=int(request.data.get("weight_grams") or 0) or None,
                dimensions_cm=str(request.data.get("dimensions_cm") or ""),
                courier=str(request.data.get("courier", "")),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "id": shipment.pk,
                "order_id": shipment.order_id,
                "awb_number": shipment.awb_number,
                "courier": shipment.courier,
                "status": shipment.status,
            },
            status=status.HTTP_201_CREATED,
        )


@method_decorator(csrf_exempt, name="dispatch")
class ShippingWebhookView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        expected_token = os.environ.get("SHIPROCKET_WEBHOOK_TOKEN", "").strip()
        if getattr(settings, "REQUIRE_SHIPPING_WEBHOOK_TOKEN", False) and not expected_token:
            counters.count(counters.WEBHOOK_REJECTED["shipping"])
            return Response(
                {"detail": "Shipping webhook is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if expected_token:
            provided = str(request.META.get("HTTP_X_API_KEY", ""))
            if not hmac.compare_digest(provided.encode("utf-8"), expected_token.encode("utf-8")):
                counters.count(counters.WEBHOOK_REJECTED["shipping"])
                return Response(
                    {"detail": "Invalid webhook token."}, status=status.HTTP_403_FORBIDDEN
                )

        awb = str(request.data.get("awb", "")).strip()
        courier_status = str(request.data.get("current_status", "")).strip()
        location = str(request.data.get("location", "")).strip()
        event_key = str(request.data.get("event_id") or f"wh:{awb}:{courier_status}:{location}")
        if not awb or not courier_status:
            return Response(
                {"detail": "awb and current_status are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            _, created = services.record_tracking_event(
                awb_number=awb,
                courier_status=courier_status,
                event_key=event_key,
                location=location,
                description=str(request.data.get("description", "")),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {"status": "recorded" if created else "duplicate_ignored"},
            status=status.HTTP_200_OK,
        )


class DeliveryEstimateView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=DeliveryEstimateSerializer)
    def get(self, request: Request) -> Response:
        pin_code = str(request.query_params.get("pin_code", "")).strip()
        try:
            weight_grams = int(request.query_params.get("weight_grams", "1000") or 1000)
        except ValueError:
            weight_grams = 1000
        try:
            lead_time_days = int(request.query_params.get("lead_time_days", "0") or 0)
        except ValueError:
            lead_time_days = 0
        result = services.estimate_delivery_for_pin(
            pin_code, weight_grams=weight_grams, lead_time_days=lead_time_days
        )
        return Response(DeliveryEstimateSerializer(result).data, status=status.HTTP_200_OK)


class OrderTrackingView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OrderTrackingSerializer)
    def get(self, request: Request, order_number: str) -> Response:
        return self.lookup(request, order_number, request.query_params)

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OrderTrackingSerializer)
    def post(self, request: Request, order_number: str) -> Response:
        return self.lookup(request, order_number, request.data)

    def lookup(self, request, order_number, credentials):
        order = get_order_for_lookup(
            order_number=order_number,
            user=request.user,
            email=str(credentials.get("email", "")),
            token=str(credentials.get("token", "")),
        )
        if order is None:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
        tracking = services.get_order_tracking(order.pk, live=True)
        order.refresh_from_db(fields=["status", "estimated_days", "expected_delivery_date"])
        if order.expected_delivery_date is None and order.status not in {
            Order.STATUS_DELIVERED,
            Order.STATUS_CANCELLED,
            Order.STATUS_REFUNDED,
            Order.STATUS_RETURNED,
        }:
            addr = getattr(order, "shipping_address", None)
            pin = getattr(addr, "postal_code", "") if addr is not None else ""
            if pin:
                est = services.estimate_delivery_for_pin(
                    pin, lead_time_days=services.order_lead_time_days(order)
                )
                if est.get("expected_delivery_date") is not None:
                    order.estimated_days = est.get("estimated_days")
                    order.expected_delivery_date = est["expected_delivery_date"]
                    order.save(update_fields=["estimated_days", "expected_delivery_date"])
        return Response(
            {
                "order_number": order.order_number,
                "order_status": order.status,
                "estimated_days": order.estimated_days,
                "expected_delivery_date": order.expected_delivery_date,
                "shipment": tracking,
            },
            headers={"Cache-Control": "private, no-store"},
        )
