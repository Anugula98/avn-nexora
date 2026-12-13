from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from audit.services import record_audit_event
from common.ratelimit import get_client_ip
from promotions import services
from promotions.models import Coupon
from promotions.serializers import CouponSerializer


class ValidateCouponView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        code = str(request.data.get("code", "")).strip()
        raw_lines = request.data.get("lines", [])
        coupon = services.get_coupon_by_code(code)
        if coupon is None:
            return Response(
                {"valid": False, "reason": "Coupon code not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        lines = [
            services.CartLineInput(
                variant_id=int(item["variant_id"]),
                line_total_inr=Decimal(str(item["line_total_inr"])),
                category_slug=str(item.get("category_slug", "")),
                brand_slug=str(item.get("brand_slug", "")),
            )
            for item in raw_lines
        ]
        user_id = request.user.pk if getattr(request.user, "is_authenticated", False) else None
        result = services.apply_coupon(
            lines=lines,
            coupon=coupon,
            user_id=user_id,
            customer_email=str(request.data.get("customer_email", "")),
        )
        return Response(services.serialize_coupon_result(result), status=status.HTTP_200_OK)


class AdminCouponListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_marketing"

    @extend_schema(responses=CouponSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(CouponSerializer(Coupon.objects.all(), many=True).data)

    @extend_schema(request=CouponSerializer, responses={201: CouponSerializer})
    @transaction.atomic
    def post(self, request: Request) -> Response:
        serializer = CouponSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        coupon = serializer.save()
        record_audit_event(
            action="create",
            model_name="promotions.Coupon",
            object_id=str(coupon.pk),
            actor=request.user,
            new_values={"code": coupon.code, "discount_type": coupon.discount_type},
            ip_address=get_client_ip(request),
        )
        return Response(CouponSerializer(coupon).data, status=status.HTTP_201_CREATED)


class AdminCouponDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_marketing"

    @extend_schema(responses=CouponSerializer)
    def get(self, request: Request, coupon_id: int) -> Response:
        coupon = get_object_or_404(Coupon, pk=coupon_id)
        return Response(CouponSerializer(coupon).data)

    @extend_schema(request=CouponSerializer, responses=CouponSerializer)
    @transaction.atomic
    def patch(self, request: Request, coupon_id: int) -> Response:
        coupon = get_object_or_404(Coupon, pk=coupon_id)
        old_values = {"is_active": coupon.is_active, "value": str(coupon.value)}
        serializer = CouponSerializer(coupon, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        coupon = serializer.save()
        record_audit_event(
            action="update",
            model_name="promotions.Coupon",
            object_id=str(coupon.pk),
            actor=request.user,
            old_values=old_values,
            new_values={"is_active": coupon.is_active, "value": str(coupon.value)},
            ip_address=get_client_ip(request),
        )
        return Response(CouponSerializer(coupon).data)

    @extend_schema(responses={204: None})
    @transaction.atomic
    def delete(self, request: Request, coupon_id: int) -> Response:
        coupon = get_object_or_404(Coupon, pk=coupon_id)
        code = coupon.code
        coupon.delete()
        record_audit_event(
            action="delete",
            model_name="promotions.Coupon",
            object_id=str(coupon_id),
            actor=request.user,
            old_values={"code": code},
            ip_address=get_client_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
