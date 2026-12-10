from __future__ import annotations

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from pricing.models import PricingConfigVersion
from pricing.serializers import PriceEstimateInputSerializer, PricingConfigVersionSerializer
from pricing.services import (
    PricingConfigNotFoundError,
    PricingRateNotFoundError,
    create_new_pricing_version,
    estimate_for_configuration,
    estimate_price,
)
from printing.services import ModelFilePermissionError, ModelFileStateError


class PriceEstimateView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=PriceEstimateInputSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        serializer = PriceEstimateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        session_key = str(request.session.session_key or "")

        try:
            if data.get("configuration_id"):
                result = estimate_for_configuration(
                    configuration_id=str(data["configuration_id"]),
                    user=request.user,
                    session_key=session_key,
                    shipping_inr=data["shipping_inr"],
                    version_number=data.get("version"),
                )
            else:
                result = estimate_price(
                    volume_cm3=data["volume_cm3"],
                    material_code=data["material_code"],
                    infill_percent=data["infill_percent"],
                    quantity=data["quantity"],
                    finish_name=data["finish_name"],
                    shipping_inr=data["shipping_inr"],
                    version_number=data.get("version"),
                )
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except (
            PricingConfigNotFoundError,
            PricingRateNotFoundError,
            ModelFileStateError,
            ValueError,
        ) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(result, status=status.HTTP_200_OK)


class AdminPricingVersionListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(responses=PricingConfigVersionSerializer(many=True))
    def get(self, request: Request) -> Response:
        versions = PricingConfigVersion.objects.prefetch_related(
            "material_rates",
            "finish_rates",
            "quantity_breaks",
        ).order_by("-version")
        return Response(
            PricingConfigVersionSerializer(versions, many=True).data, status=status.HTTP_200_OK
        )

    @extend_schema(
        request=PricingConfigVersionSerializer, responses={201: PricingConfigVersionSerializer}
    )
    def post(self, request: Request) -> Response:
        serializer = PricingConfigVersionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        version_obj = create_new_pricing_version(
            actor=request.user,
            data=serializer.validated_data,
        )
        return Response(
            PricingConfigVersionSerializer(version_obj).data,
            status=status.HTTP_201_CREATED,
        )
