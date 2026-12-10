from __future__ import annotations

from decimal import Decimal, InvalidOperation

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
from catalog.models import ProductVariant
from common.flags import flag_required
from pricing import master_services
from pricing.master_serializers import (
    CostPriceSerializer,
    CurrencyExchangeRateSerializer,
    CurrencySerializer,
    CustomerPriceGroupSerializer,
    PriceHistorySerializer,
    PriceListItemSerializer,
    PriceListSerializer,
    PricingRuleSerializer,
    QuantityPriceTierSerializer,
)
from pricing.models import (
    CostPrice,
    Currency,
    CurrencyExchangeRate,
    CustomerPriceGroup,
    PriceHistory,
    PriceList,
    PriceListItem,
    PricingRule,
    QuantityPriceTier,
)


class CurrencyListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=CurrencySerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = Currency.objects.filter(is_active=True)
        return Response(CurrencySerializer(qs, many=True).data)


class PublicCustomerPriceGroupListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=CustomerPriceGroupSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = CustomerPriceGroup.objects.filter(is_active=True, requires_approval=False)
        return Response(CustomerPriceGroupSerializer(qs, many=True).data)


class SKUResolvePriceView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        sku = str(request.query_params.get("sku", "")).strip()
        if not sku:
            return Response({"detail": "sku query parameter is required."}, status=400)
        variant = get_object_or_404(ProductVariant, sku=sku, is_active=True)
        try:
            qty = max(1, int(request.query_params.get("quantity", "1")))
        except ValueError:
            qty = 1
        data = master_services.resolve_sku_price(
            variant=variant,
            quantity=qty,
            user=request.user,
            customer_group_code=str(request.query_params.get("customer_group", "")).strip(),
            seller_state=str(request.query_params.get("seller_state", "Karnataka")),
            buyer_state=str(request.query_params.get("buyer_state", "Karnataka")),
        )
        return Response(data)


class AdminPriceListListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=PriceListSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = PriceList.objects.select_related("currency", "customer_price_group").all()
        return Response(PriceListSerializer(qs, many=True).data)

    @extend_schema(request=PriceListSerializer, responses={201: PriceListSerializer})
    def post(self, request: Request) -> Response:
        serializer = PriceListSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            obj = serializer.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        master_services.invalidate_pricing_cache()
        return Response(PriceListSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminPriceListItemListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=PriceListItemSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = PriceListItem.objects.select_related("price_list", "variant").all()
        if pl := str(request.query_params.get("price_list", "")).strip():
            qs = qs.filter(price_list__code=pl)
        if sku := str(request.query_params.get("sku", "")).strip():
            qs = qs.filter(variant__sku=sku)
        return Response(PriceListItemSerializer(qs, many=True).data)

    @extend_schema(request=PriceListItemSerializer, responses={201: PriceListItemSerializer})
    def post(self, request: Request) -> Response:
        serializer = PriceListItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vd = serializer.validated_data
        try:
            item = master_services.update_price_list_item_with_history(
                price_list=vd["price_list"],
                variant=vd["variant"],
                new_selling_price=vd["selling_price"],
                new_mrp=vd.get("mrp"),
                minimum_selling_price=vd.get("minimum_selling_price"),
                effective_from=vd.get("effective_from"),
                effective_to=vd.get("effective_to"),
                reason=str(request.data.get("change_reason", "API price update")),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PriceListItemSerializer(item).data, status=status.HTTP_201_CREATED)


class AdminQuantityPriceTierListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=QuantityPriceTierSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            QuantityPriceTierSerializer(QuantityPriceTier.objects.all(), many=True).data
        )

    @extend_schema(
        request=QuantityPriceTierSerializer,
        responses={201: QuantityPriceTierSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = QuantityPriceTierSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            obj = serializer.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        master_services.invalidate_pricing_cache()
        return Response(QuantityPriceTierSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminCostPriceListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=CostPriceSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = CostPrice.objects.select_related("variant", "currency").all()
        return Response(CostPriceSerializer(qs, many=True).data)

    @extend_schema(request=CostPriceSerializer, responses={201: CostPriceSerializer})
    def post(self, request: Request) -> Response:
        serializer = CostPriceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            obj = serializer.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CostPriceSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminPriceHistoryListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=PriceHistorySerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = PriceHistory.objects.select_related("variant", "price_list").all()[:200]
        return Response(PriceHistorySerializer(qs, many=True).data)


class AdminPricingRuleListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=PricingRuleSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(PricingRuleSerializer(PricingRule.objects.all(), many=True).data)

    @extend_schema(request=PricingRuleSerializer, responses={201: PricingRuleSerializer})
    def post(self, request: Request) -> Response:
        serializer = PricingRuleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            obj = serializer.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        master_services.invalidate_pricing_cache()
        return Response(PricingRuleSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminCurrencyExchangeRateListCreateView(APIView):
    # F1 scope decision: no price calculation reads exchange rates yet, so the API is hidden
    # until multi-currency pricing exists. Enable with set_flag("fx_exchange_rates_api", True).
    permission_classes = [flag_required("fx_exchange_rates_api"), RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=CurrencyExchangeRateSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = CurrencyExchangeRate.objects.select_related(
            "source_currency", "target_currency"
        ).all()
        return Response(CurrencyExchangeRateSerializer(qs, many=True).data)

    @extend_schema(
        request=CurrencyExchangeRateSerializer,
        responses={201: CurrencyExchangeRateSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = CurrencyExchangeRateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            obj = serializer.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CurrencyExchangeRateSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminMarginCalculatorView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        sku = str(request.query_params.get("sku", "")).strip()
        if not sku:
            return Response(master_services.generate_pricing_profitability_report())
        variant = get_object_or_404(ProductVariant, sku=sku)
        sell_raw = request.query_params.get("selling_price")
        sell_dec = None
        if sell_raw is not None:
            try:
                sell_dec = Decimal(str(sell_raw))
            except InvalidOperation:
                return Response({"detail": "Invalid selling_price."}, status=400)
        return Response(
            master_services.calculate_sku_margin(
                variant=variant, selling_price_incl_gst=sell_dec
            )
        )
