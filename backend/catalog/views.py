from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from audit.services import record_audit_event
from catalog import services
from catalog.models import (
    AttributeDefinition,
    AttributeValue,
    Brand,
    Category,
    Product,
    ProductVariant,
)
from catalog.serializers import (
    AdminProductWriteSerializer,
    AdminVariantWriteSerializer,
    BrandSerializer,
    CategorySerializer,
    ProductDetailSerializer,
    ProductListSerializer,
    ProductMediaSerializer,
    ProductVariantSerializer,
)
from common.ratelimit import get_client_ip
from inventory.services import get_stock_status_map


def _build_stock_map_for_products(products: list[Product]) -> dict[int, dict[str, Any]]:
    variant_ids = [v.pk for p in products for v in p.variants.all()]
    return get_stock_status_map(variant_ids)


class BrandListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        brands = Brand.objects.filter(is_active=True)
        return Response(BrandSerializer(brands, many=True).data)


class CategoryListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        return Response(services.get_cached_active_categories())


class ProductListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        qs = services.search_products(dict(request.query_params.items()))
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        products = list(page) if page is not None else list(qs)
        stock_map = _build_stock_map_for_products(products)
        serializer = ProductListSerializer(products, many=True, context={"stock_map": stock_map})
        if page is not None:
            return paginator.get_paginated_response(serializer.data)
        return Response(serializer.data)


class ProductDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request, slug: str) -> Response:
        product = get_object_or_404(
            services.public_products()
            .select_related("brand", "category")
            .prefetch_related(
                "variants",
                "media",
                "attributes__definition",
                "compatible_with__target_product",
            ),
            slug=slug,
        )
        stock_map = _build_stock_map_for_products([product])
        serializer = ProductDetailSerializer(product, context={"stock_map": stock_map})
        return Response(serializer.data)


class SearchSuggestionsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        q = str(request.query_params.get("q", ""))
        if request.query_params.get("include_categories") == "1":
            return Response({
                "products": services.search_suggestions(q),
                "categories": services.search_category_suggestions(q),
            })
        return Response(services.search_suggestions(q))


class ProductFacetsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        product_type = request.query_params.get("product_type", "")
        products = services.search_products({"product_type": product_type}).order_by()
        if category := request.query_params.get("category"):
            products = products.filter(
                Q(category__slug=category) | Q(category__parent__slug=category)
            )
        variants = ProductVariant.objects.filter(
            is_active=True, product_id__in=products.values("pk")
        )
        facets = {
            key: list(
                variants.exclude(**{key: ""})
                .values_list(key, flat=True)
                .order_by(key)
                .distinct()[:80]
            )
            for key in ("material", "colour")
        }
        attributes = AttributeValue.objects.filter(
            product_id__in=products.values("pk"),
            definition__code__in=services.CATALOG_ATTRIBUTE_FILTERS,
        ).exclude(value="")
        for code, value in attributes.values_list("definition__code", "value").order_by(
            "definition__code", "value",
        ).distinct()[:500]:
            facets.setdefault(code, []).append(value)

        defs_qs = AttributeDefinition.objects.filter(
            code__in=services.CATALOG_ATTRIBUTE_FILTERS
        ).order_by("sort_order", "name")
        if product_type:
            defs_qs = defs_qs.filter(product_type=product_type)
        seen_codes: set[str] = set()
        attribute_filters: list[dict[str, Any]] = []
        for defn in defs_qs:
            if defn.code in seen_codes:
                continue
            seen_codes.add(defn.code)
            attribute_filters.append(
                {
                    "code": defn.code,
                    "name": defn.name,
                    "unit": defn.unit,
                    "options": facets.get(defn.code, []),
                }
            )

        response_data: dict[str, Any] = {
            **facets,
            "product_types": [
                {"value": code, "label": label} for code, label in Product.PRODUCT_TYPES
            ],
            "attribute_filters": attribute_filters,
        }
        return Response(response_data)


class ProductCompareView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        raw_ids = str(request.query_params.get("ids", "")).strip()
        try:
            product_ids = [int(x) for x in raw_ids.split(",") if x.strip()]
        except ValueError:
            return Response({"detail": "Invalid product IDs."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            result = services.compare_products(product_ids)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result)


class AdminBrandListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        return Response(BrandSerializer(Brand.objects.all(), many=True).data)

    def post(self, request: Request) -> Response:
        serializer = BrandSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        brand = serializer.save()
        record_audit_event(
            action="create",
            model_name="catalog.Brand",
            object_id=str(brand.pk),
            actor=request.user,
            new_values={"name": brand.name, "slug": brand.slug},
            ip_address=get_client_ip(request),
        )
        return Response(BrandSerializer(brand).data, status=status.HTTP_201_CREATED)


class AdminCategoryListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        return Response(
            CategorySerializer(Category.objects.select_related("parent").all(), many=True).data
        )

    def post(self, request: Request) -> Response:
        serializer = CategorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        services.invalidate_catalog_cache()
        record_audit_event(
            action="create",
            model_name="catalog.Category",
            object_id=str(category.pk),
            actor=request.user,
            new_values={"name": category.name, "slug": category.slug},
            ip_address=get_client_ip(request),
        )
        return Response(CategorySerializer(category).data, status=status.HTTP_201_CREATED)


class AdminProductListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        qs = (
            Product.objects.select_related("brand", "category")
            .prefetch_related("variants", "media", "attributes__definition")
            .all()
        )
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        products = list(page) if page is not None else list(qs)
        stock_map = _build_stock_map_for_products(products)
        serializer = ProductListSerializer(products, many=True, context={"stock_map": stock_map})
        if page is not None:
            return paginator.get_paginated_response(serializer.data)
        return Response(serializer.data)

    def post(self, request: Request) -> Response:
        serializer = AdminProductWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data.pop("attributes", [])
        product = serializer.save()
        for item in attrs:
            services.set_product_attribute(
                product=product,
                code=str(item.get("code", "")),
                name=str(item.get("name", "")),
                value=str(item.get("value", "")),
                unit=str(item.get("unit", "")),
            )
        services.update_product_search_vector(product.pk)
        record_audit_event(
            action="create",
            model_name="catalog.Product",
            object_id=str(product.pk),
            actor=request.user,
            new_values={"name": product.name, "slug": product.slug, "type": product.product_type},
            ip_address=get_client_ip(request),
        )
        return Response(ProductDetailSerializer(product).data, status=status.HTTP_201_CREATED)


class AdminProductDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request, product_id: int) -> Response:
        product = get_object_or_404(Product, pk=product_id)
        return Response(ProductDetailSerializer(product).data)

    def patch(self, request: Request, product_id: int) -> Response:
        product = get_object_or_404(Product, pk=product_id)
        old_values = {"name": product.name, "is_active": product.is_active}
        serializer = AdminProductWriteSerializer(product, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data.pop("attributes", None)
        product = serializer.save()
        if attrs is not None:
            for item in attrs:
                services.set_product_attribute(
                    product=product,
                    code=str(item.get("code", "")),
                    name=str(item.get("name", "")),
                    value=str(item.get("value", "")),
                    unit=str(item.get("unit", "")),
                )
        services.update_product_search_vector(product.pk)
        record_audit_event(
            action="update",
            model_name="catalog.Product",
            object_id=str(product.pk),
            actor=request.user,
            old_values=old_values,
            new_values={"name": product.name, "is_active": product.is_active},
            ip_address=get_client_ip(request),
        )
        return Response(ProductDetailSerializer(product).data)

    def delete(self, request: Request, product_id: int) -> Response:
        product = get_object_or_404(Product, pk=product_id)
        old_values = {"name": product.name, "slug": product.slug}
        product.delete()
        record_audit_event(
            action="delete",
            model_name="catalog.Product",
            object_id=str(product_id),
            actor=request.user,
            old_values=old_values,
            ip_address=get_client_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminVariantCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def post(self, request: Request, product_id: int) -> Response:
        product = get_object_or_404(Product, pk=product_id)
        serializer = AdminVariantWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        variant: ProductVariant = serializer.save(product=product)
        record_audit_event(
            action="create",
            model_name="catalog.ProductVariant",
            object_id=str(variant.pk),
            actor=request.user,
            new_values={"sku": variant.sku, "price_inr": str(variant.price_inr)},
            ip_address=get_client_ip(request),
        )
        return Response(ProductVariantSerializer(variant).data, status=status.HTTP_201_CREATED)


class AdminProductMediaUploadView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request: Request, product_id: int) -> Response:
        product = get_object_or_404(Product, pk=product_id)
        file_obj = request.FILES.get("file")
        if file_obj is None:
            return Response({"detail": "No file uploaded."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            media = services.upload_product_media(
                product=product,
                uploaded_file=file_obj,
                alt_text=str(request.data.get("alt_text", "")),
                is_primary=str(request.data.get("is_primary", "")).lower() in ("true", "1"),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        record_audit_event(
            action="create",
            model_name="catalog.ProductMedia",
            object_id=str(media.pk),
            actor=request.user,
            new_values={"image_url": media.image_url},
            ip_address=get_client_ip(request),
        )
        return Response(ProductMediaSerializer(media).data, status=status.HTTP_201_CREATED)


class AdminProductCSVImportView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request: Request) -> Response:
        if "file" in request.FILES:
            csv_text = request.FILES["file"].read().decode("utf-8")
        else:
            csv_text = str(request.data.get("csv", ""))
        if not csv_text.strip():
            return Response(
                {"detail": "CSV content is required."}, status=status.HTTP_400_BAD_REQUEST
            )
        result = services.import_products_csv(csv_text=csv_text, actor=request.user)
        return Response(result, status=status.HTTP_200_OK)


class AdminProductCSVExportView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> HttpResponse:
        csv_content = services.export_products_csv()
        response = HttpResponse(csv_content, content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="avn_nexora_products.csv"'
        return response
