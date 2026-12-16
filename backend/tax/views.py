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
from catalog.models import Product, ProductVariant
from checkout.sellers import charges_gst
from tax import services
from tax.models import (
    HSNCode,
    ProductTaxMapping,
    SACCode,
    TaxCategory,
    TaxJurisdiction,
    TaxRate,
    TaxRule,
    TaxTreatmentChoices,
    TaxVerificationStatus,
    VariantTaxMapping,
)
from tax.serializers import (
    HSNCodeSerializer,
    ProductTaxMappingSerializer,
    SACCodeSerializer,
    TaxCategorySerializer,
    TaxJurisdictionSerializer,
    TaxRateSerializer,
    TaxRuleSerializer,
    VariantTaxMappingSerializer,
)


class TaxJurisdictionListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=TaxJurisdictionSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = TaxJurisdiction.objects.filter(is_active=True).order_by("state_code")
        return Response(TaxJurisdictionSerializer(qs, many=True).data)


class GSTINValidateView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        gstin = str(request.data.get("gstin", ""))
        return Response(services.validate_gstin_format(gstin))


class TaxEstimateView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        raw_amount = request.data.get("amount_inr", "0")
        raw_rate = request.data.get("gst_rate", "18")
        raw_cess = request.data.get("cess_rate", "0")
        raw_discount = request.data.get("discount_inr", "0")
        try:
            amount = Decimal(str(raw_amount))
            rate = Decimal(str(raw_rate))
            cess = Decimal(str(raw_cess))
            discount = Decimal(str(raw_discount))
        except InvalidOperation:
            return Response(
                {"detail": "Invalid numeric monetary/rate input."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if amount < 0 or rate < 0 or cess < 0 or discount < 0:
            return Response(
                {"detail": "Monetary amounts and rates cannot be negative."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sku = str(request.data.get("sku", "")).strip()
        product_slug = str(request.data.get("product_slug", "")).strip()
        treatment = str(request.data.get("tax_treatment", TaxTreatmentChoices.TAXABLE)).strip()
        price_includes_tax = bool(request.data.get("price_includes_tax", True))

        resolved_meta = None
        if sku or product_slug:
            variant = (
                ProductVariant.objects.select_related("product").filter(sku=sku).first()
                if sku
                else None
            )
            product = (
                variant.product
                if variant
                else Product.objects.filter(slug=product_slug).first()
            )
            resolved_meta = services.resolve_tax_for_item(product=product, variant=variant)
            if resolved_meta["resolved"]:
                rate = Decimal(str(resolved_meta["gst_rate"]))
                cess = Decimal(str(resolved_meta["cess_rate"]))
                treatment = str(resolved_meta["tax_treatment"])
                price_includes_tax = bool(resolved_meta["price_includes_tax"])

        if not charges_gst():
            rate = cess = Decimal("0.00")
        breakdown = services.calculate_gst_breakdown(
            amount_inr=amount,
            gst_rate=rate,
            cess_rate=cess,
            price_includes_tax=price_includes_tax,
            seller_state=str(request.data.get("seller_state", "Karnataka")),
            buyer_state=str(request.data.get("buyer_state", "Karnataka")),
            tax_treatment=treatment,
            discount_inr=discount,
        )
        return Response({**breakdown, "classification": resolved_meta})


class ProductTaxResolveView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, slug: str) -> Response:
        product = get_object_or_404(Product, slug=slug, is_active=True)
        sku = str(request.query_params.get("sku", "")).strip()
        variant = (
            product.variants.filter(sku=sku, is_active=True).first()
            if sku
            else product.variants.filter(is_active=True).first()
        )
        return Response(services.resolve_tax_for_item(product=product, variant=variant))


class AdminTaxCategoryListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=TaxCategorySerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(TaxCategorySerializer(TaxCategory.objects.all(), many=True).data)

    @extend_schema(request=TaxCategorySerializer, responses={201: TaxCategorySerializer})
    def post(self, request: Request) -> Response:
        serializer = TaxCategorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        services.invalidate_tax_cache()
        return Response(TaxCategorySerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminTaxRateListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=TaxRateSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            TaxRateSerializer(TaxRate.objects.select_related("tax_category").all(), many=True).data
        )

    @extend_schema(request=TaxRateSerializer, responses={201: TaxRateSerializer})
    def post(self, request: Request) -> Response:
        serializer = TaxRateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            obj = serializer.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        services.invalidate_tax_cache()
        return Response(TaxRateSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminHSNCodeListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=HSNCodeSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            HSNCodeSerializer(HSNCode.objects.select_related("tax_category").all(), many=True).data
        )

    @extend_schema(request=HSNCodeSerializer, responses={201: HSNCodeSerializer})
    def post(self, request: Request) -> Response:
        serializer = HSNCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            obj = serializer.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        services.invalidate_tax_cache()
        return Response(HSNCodeSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminSACCodeListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=SACCodeSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            SACCodeSerializer(SACCode.objects.select_related("tax_category").all(), many=True).data
        )

    @extend_schema(request=SACCodeSerializer, responses={201: SACCodeSerializer})
    def post(self, request: Request) -> Response:
        serializer = SACCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            obj = serializer.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        services.invalidate_tax_cache()
        return Response(SACCodeSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminProductTaxMappingListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=ProductTaxMappingSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = ProductTaxMapping.objects.select_related(
            "product", "hsn_code", "sac_code", "tax_category"
        ).all()
        return Response(ProductTaxMappingSerializer(qs, many=True).data)

    @extend_schema(
        request=ProductTaxMappingSerializer,
        responses={201: ProductTaxMappingSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = ProductTaxMappingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            obj = serializer.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        services.invalidate_tax_cache()
        return Response(ProductTaxMappingSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminVariantTaxMappingListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=VariantTaxMappingSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = VariantTaxMapping.objects.select_related(
            "variant", "hsn_code", "sac_code", "tax_category"
        ).all()
        return Response(VariantTaxMappingSerializer(qs, many=True).data)

    @extend_schema(
        request=VariantTaxMappingSerializer,
        responses={201: VariantTaxMappingSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = VariantTaxMappingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            obj = serializer.save()
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        services.invalidate_tax_cache()
        return Response(VariantTaxMappingSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminTaxRuleListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=TaxRuleSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(TaxRuleSerializer(TaxRule.objects.all(), many=True).data)

    @extend_schema(request=TaxRuleSerializer, responses={201: TaxRuleSerializer})
    def post(self, request: Request) -> Response:
        serializer = TaxRuleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        services.invalidate_tax_cache()
        return Response(TaxRuleSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminTaxVerifyView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    _MODEL_MAP = {
        "rate": (TaxRate, TaxRateSerializer),
        "hsn": (HSNCode, HSNCodeSerializer),
        "sac": (SACCode, SACCodeSerializer),
        "product_mapping": (ProductTaxMapping, ProductTaxMappingSerializer),
        "variant_mapping": (VariantTaxMapping, VariantTaxMappingSerializer),
    }

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request, kind: str, obj_id: int) -> Response:
        entry = self._MODEL_MAP.get(kind)
        if entry is None:
            return Response({"detail": "Unknown tax record kind."}, status=400)
        model_cls, ser_cls = entry
        obj = get_object_or_404(model_cls, pk=obj_id)
        v_status = str(request.data.get("verification_status", "")).strip()
        if v_status not in {c[0] for c in TaxVerificationStatus.choices}:
            return Response({"detail": "Invalid verification_status."}, status=400)
        updated = services.verify_tax_object(obj, verification_status=v_status, actor=request.user)
        return Response(ser_cls(updated).data)


class AdminTaxReportsView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        report_kind = str(request.query_params.get("type", "sales_summary")).strip()
        if report_kind == "missing":
            return Response(services.get_missing_and_unverified_classifications())
        return Response(services.generate_gst_sales_report())
