from __future__ import annotations

import hashlib
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from audit.services import record_audit_event
from catalog import compatibility_services, services, stock_alerts
from catalog.models import (
    AttributeDefinition,
    AttributeGroup,
    AttributeOption,
    AttributeValue,
    Brand,
    Category,
    CompatibilityRule,
    CompatibilityType,
    Product,
    ProductCompatibility,
    ProductTypeAttribute,
    ProductVariant,
    VariantAttributeValue,
    VariantCompatibility,
    VerificationStatusChoices,
)
from catalog.serializers import (
    AdminProductWriteSerializer,
    AdminVariantWriteSerializer,
    AttributeDefinitionSerializer,
    AttributeGroupSerializer,
    AttributeOptionSerializer,
    AttributeValueSerializer,
    BrandSerializer,
    CategorySerializer,
    CompatibilityRuleSerializer,
    CompatibilityTypeSerializer,
    ProductCompatibilitySerializer,
    ProductDetailSerializer,
    ProductListSerializer,
    ProductMediaSerializer,
    ProductTypeAttributeSerializer,
    ProductVariantSerializer,
    StockAlertSerializer,
    VariantAttributeValueSerializer,
    VariantCompatibilitySerializer,
)
from catalog.spools import spool_prices
from common.ratelimit import get_client_ip, is_rate_limited
from inventory.services import get_stock_status_map


def _build_stock_map_for_products(products: list[Product]) -> dict[int, dict[str, Any]]:
    variant_ids = [v.pk for p in products for v in p.variants.all()]
    return get_stock_status_map(variant_ids)


class BrandListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=BrandSerializer(many=True))
    def get(self, request: Request) -> Response:
        brands = Brand.objects.filter(is_active=True)
        return Response(BrandSerializer(brands, many=True).data)


class CategoryListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(services.get_cached_active_categories())


# Lists that many visitors open. A search or a price range is different for nearly everyone, and
# keeping each of those would only fill the memory.
SHARED_LIST_FILTERS = {"page", "category", "product_type", "sort", "in_stock"}
SHARED_LIST_SORTS = {"", "price_asc", "price_desc", "newest", "name"}


def _shared_list_key(request: Request) -> str | None:
    """Where the finished list is kept for all visitors, or None when it must be built anew."""
    params = request.query_params
    if (
        settings.PRODUCT_LIST_CACHE_SECONDS <= 0
        or request.user.is_authenticated
        or not set(params) <= SHARED_LIST_FILTERS
        or any(len(values) > 1 for _, values in params.lists())
        or params.get("sort", "") not in SHARED_LIST_SORTS
        or params.get("in_stock", "") not in {"", "1", "true"}
    ):
        return None
    # The whole address, because the links to the next and previous page contain it.
    address = request.build_absolute_uri()
    return f"catalog:list:{hashlib.sha256(address.encode()).hexdigest()}"


class ProductListView(APIView):
    permission_classes = [AllowAny]

    # APIView ignores pagination_class at runtime; drf_spectacular reads it to document
    # the paginated envelope that get() builds by hand with PageNumberPagination.
    pagination_class = PageNumberPagination

    @extend_schema(responses=ProductListSerializer(many=True))
    def get(self, request: Request) -> Response:
        key = _shared_list_key(request)
        if key and (kept := cache.get(key)) is not None:
            return Response(kept)
        qs = services.search_products(dict(request.query_params.items()))
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        products = list(page) if page is not None else list(qs)
        stock_map = _build_stock_map_for_products(products)
        serializer = ProductListSerializer(products, many=True, context={"stock_map": stock_map})
        if page is not None:
            response = paginator.get_paginated_response(serializer.data)
        else:
            response = Response(serializer.data)
        if key:
            cache.set(key, response.data, timeout=settings.PRODUCT_LIST_CACHE_SECONDS)
        return response


class ProductDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=ProductDetailSerializer)
    def get(self, request: Request, slug: str) -> Response:
        product = get_object_or_404(
            services.public_products()
            .select_related("brand", "category")
            .prefetch_related(
                "variants__attribute_values__attribute__group",
                "variants__selling_prices",
                "media_links__media_asset",
                "attributes__definition__group",
                "key_facts",
                "printer_fit",
                Prefetch(
                    "compatible_with",
                    queryset=ProductCompatibility.objects.filter(
                        is_active=True,
                        verification_status=VerificationStatusChoices.VERIFIED,
                        target_product__in=services.public_products(),
                    ).select_related("target_product", "compatibility_type"),
                ),
            ),
            slug=slug,
        )
        stock_map = _build_stock_map_for_products([product])
        serializer = ProductDetailSerializer(
            product,
            context={"stock_map": stock_map, "include_variant_attributes": True},
        )
        return Response(serializer.data)


class StockAlertCreateView(APIView):
    """ "Notify me" on an out-of-stock product."""

    permission_classes = [AllowAny]

    @extend_schema(request=StockAlertSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        serializer = StockAlertSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        if is_rate_limited(
            "stock_alert", get_client_ip(request), limit=10, window_seconds=600
        ) or is_rate_limited("stock_alert_email", email, limit=20, window_seconds=86400):
            return Response(
                {"detail": "Too many requests. Please try again in a few minutes."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        try:
            stock_alerts.request_alert(
                variant_id=serializer.validated_data["variant_id"], email=email
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        # The same answer for a repeated request: it does not tell who asked before.
        return Response({"status": "saved"}, status=status.HTTP_201_CREATED)


class SearchSuggestionsView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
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

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        product_type = request.query_params.get("product_type", "")
        category = request.query_params.get("category", "")
        products = services.search_products({"product_type": product_type}).order_by()
        if category:
            products = products.filter(
                Q(category__slug=category) | Q(category__parent__slug=category)
            )
        variants = ProductVariant.objects.filter(
            is_active=True, product_id__in=products.values("pk")
        )
        facets: dict[str, Any] = {
            key: list(
                variants.exclude(**{key: ""})
                .values_list(key, flat=True)
                .order_by(key)
                .distinct()[:80]
            )
            for key in ("material", "colour")
        }
        dynamic_facets = services.get_dynamic_attribute_facets(
            product_type=product_type,
            category_slug=category,
        )
        facets.update(dynamic_facets["legacy"])
        attribute_filters: list[dict[str, Any]] = [
            {
                "code": item["code"],
                "name": item["name"],
                "unit": item["unit"],
                "data_type": item["data_type"],
                "options": item["values"],
                "option_items": item["options"],
                **(
                    {"min": item["min"], "max": item["max"]}
                    if "min" in item and "max" in item
                    else {}
                ),
            }
            for item in dynamic_facets["rich"]
        ]

        # Only the types that have a product here; the chosen type does not hide the others.
        in_scope = services.public_products()
        if category:
            in_scope = in_scope.filter(
                Q(category__slug=category) | Q(category__parent__slug=category)
            )
        used = set(in_scope.order_by().values_list("product_type", flat=True).distinct())
        response_data: dict[str, Any] = {
            **facets,
            "product_types": [
                {"value": code, "label": label}
                for code, label in Product.PRODUCT_TYPES
                if code in used
            ],
            "attribute_filters": attribute_filters,
        }
        return Response(response_data)


class SpoolPricesView(APIView):
    """One spool against the packs, at today's shop prices. Empty when there are no packs."""

    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(spool_prices() or {})


class ProductCompareView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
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

    @extend_schema(responses=BrandSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(BrandSerializer(Brand.objects.all(), many=True).data)

    @extend_schema(request=BrandSerializer, responses={201: BrandSerializer})
    @transaction.atomic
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

    @extend_schema(responses=CategorySerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            CategorySerializer(Category.objects.select_related("parent").all(), many=True).data
        )

    @extend_schema(request=CategorySerializer, responses={201: CategorySerializer})
    def post(self, request: Request) -> Response:
        serializer = CategorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            category = serializer.save()
            record_audit_event(
                action="create",
                model_name="catalog.Category",
                object_id=str(category.pk),
                actor=request.user,
                new_values={"name": category.name, "slug": category.slug},
                ip_address=get_client_ip(request),
            )
        services.invalidate_catalog_cache()
        return Response(CategorySerializer(category).data, status=status.HTTP_201_CREATED)


class AdminProductListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    # APIView ignores pagination_class at runtime; drf_spectacular reads it to document
    # the paginated envelope that get() builds by hand with PageNumberPagination.
    pagination_class = PageNumberPagination

    @extend_schema(responses=ProductListSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = (
            Product.objects.select_related("brand", "category")
            .prefetch_related(
                "variants__selling_prices", "media_links__media_asset", "attributes__definition"
            )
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

    @extend_schema(request=AdminProductWriteSerializer, responses={201: ProductDetailSerializer})
    @transaction.atomic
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
        data = ProductDetailSerializer(product, context={"as_stored": True}).data
        return Response(data, status=status.HTTP_201_CREATED)


class AdminProductDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=ProductDetailSerializer)
    def get(self, request: Request, product_id: int) -> Response:
        product = get_object_or_404(Product, pk=product_id)
        return Response(ProductDetailSerializer(product, context={"as_stored": True}).data)

    @extend_schema(request=AdminProductWriteSerializer, responses=ProductDetailSerializer)
    @transaction.atomic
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
        return Response(ProductDetailSerializer(product, context={"as_stored": True}).data)

    @extend_schema(responses={204: None})
    @transaction.atomic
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

    @extend_schema(request=AdminVariantWriteSerializer, responses={201: ProductVariantSerializer})
    @transaction.atomic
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
        # Staff see the stored rate, also while the shop charges no GST.
        data = ProductVariantSerializer(variant, context={"charges_gst": True}).data
        return Response(data, status=status.HTTP_201_CREATED)


class AdminProductMediaUploadView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: ProductMediaSerializer})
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
        record_audit_event(  # transaction-ok: the file is already stored
            action="create",
            model_name="media_master.MediaLink",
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

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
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

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> HttpResponse:
        csv_content = services.export_products_csv()
        response = HttpResponse(csv_content, content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="avn_nexora_products.csv"'
        return response


class PublicAttributeSchemaView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        product_type = str(request.query_params.get("product_type", "")).strip()
        groups = AttributeGroup.objects.filter(is_active=True).order_by("position", "name")
        mappings = ProductTypeAttribute.objects.filter(
            is_active=True,
            attribute__is_active=True,
        ).select_related("attribute__group").prefetch_related("attribute__options")
        if product_type:
            mappings = mappings.filter(product_type=product_type)
        return Response(
            {
                "groups": AttributeGroupSerializer(groups, many=True).data,
                "mappings": ProductTypeAttributeSerializer(mappings, many=True).data,
            }
        )


class AdminAttributeGroupListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=AttributeGroupSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = AttributeGroup.objects.all().order_by("position", "name")
        return Response(AttributeGroupSerializer(qs, many=True).data)

    @extend_schema(request=AttributeGroupSerializer, responses={201: AttributeGroupSerializer})
    def post(self, request: Request) -> Response:
        serializer = AttributeGroupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group = serializer.save()
        return Response(AttributeGroupSerializer(group).data, status=status.HTTP_201_CREATED)


class AdminAttributeGroupDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(request=AttributeGroupSerializer, responses=AttributeGroupSerializer)
    def patch(self, request: Request, group_id: int) -> Response:
        group = get_object_or_404(AttributeGroup, pk=group_id)
        serializer = AttributeGroupSerializer(group, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, group_id: int) -> Response:
        group = get_object_or_404(AttributeGroup, pk=group_id)
        group.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminAttributeDefinitionListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    # APIView ignores pagination_class at runtime; drf_spectacular reads it to document
    # the paginated envelope that get() builds by hand with PageNumberPagination.
    pagination_class = PageNumberPagination

    @extend_schema(responses=AttributeDefinitionSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = AttributeDefinition.objects.select_related("group").prefetch_related("options").all()
        if group_code := str(request.query_params.get("group", "")).strip():
            qs = qs.filter(group__code=group_code)
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        items = list(page) if page is not None else list(qs)
        serializer = AttributeDefinitionSerializer(items, many=True)
        if page is not None:
            return paginator.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @extend_schema(
        request=AttributeDefinitionSerializer,
        responses={201: AttributeDefinitionSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = AttributeDefinitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        defn = serializer.save()
        return Response(
            AttributeDefinitionSerializer(defn).data,
            status=status.HTTP_201_CREATED,
        )


class AdminAttributeDefinitionDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(request=AttributeDefinitionSerializer, responses=AttributeDefinitionSerializer)
    def patch(self, request: Request, definition_id: int) -> Response:
        defn = get_object_or_404(AttributeDefinition, pk=definition_id)
        serializer = AttributeDefinitionSerializer(defn, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, definition_id: int) -> Response:
        defn = get_object_or_404(AttributeDefinition, pk=definition_id)
        defn.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminAttributeOptionListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=AttributeOptionSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = AttributeOption.objects.select_related("attribute").all()
        if (attr_id := request.query_params.get("attribute", "")) and attr_id.isdigit():
            qs = qs.filter(attribute_id=int(attr_id))
        return Response(AttributeOptionSerializer(qs, many=True).data)

    @extend_schema(request=AttributeOptionSerializer, responses={201: AttributeOptionSerializer})
    def post(self, request: Request) -> Response:
        serializer = AttributeOptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        opt = serializer.save()
        return Response(AttributeOptionSerializer(opt).data, status=status.HTTP_201_CREATED)


class AdminAttributeOptionDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(request=AttributeOptionSerializer, responses=AttributeOptionSerializer)
    def patch(self, request: Request, option_id: int) -> Response:
        opt = get_object_or_404(AttributeOption, pk=option_id)
        serializer = AttributeOptionSerializer(opt, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, option_id: int) -> Response:
        opt = get_object_or_404(AttributeOption, pk=option_id)
        opt.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminProductTypeAttributeListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=ProductTypeAttributeSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = ProductTypeAttribute.objects.select_related("attribute").all()
        if pt := str(request.query_params.get("product_type", "")).strip():
            qs = qs.filter(product_type=pt)
        return Response(ProductTypeAttributeSerializer(qs, many=True).data)

    @extend_schema(
        request=ProductTypeAttributeSerializer,
        responses={201: ProductTypeAttributeSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = ProductTypeAttributeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mapping = serializer.save()
        return Response(
            ProductTypeAttributeSerializer(mapping).data,
            status=status.HTTP_201_CREATED,
        )


class AdminProductTypeAttributeDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(request=ProductTypeAttributeSerializer, responses=ProductTypeAttributeSerializer)
    def patch(self, request: Request, mapping_id: int) -> Response:
        mapping = get_object_or_404(ProductTypeAttribute, pk=mapping_id)
        serializer = ProductTypeAttributeSerializer(mapping, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, mapping_id: int) -> Response:
        mapping = get_object_or_404(ProductTypeAttribute, pk=mapping_id)
        mapping.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminProductAttributeValueView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=AttributeValueSerializer(many=True))
    def get(self, request: Request, product_id: int) -> Response:
        product = get_object_or_404(Product, pk=product_id)
        vals = AttributeValue.objects.filter(product=product).select_related("definition__group")
        return Response(AttributeValueSerializer(vals, many=True).data)

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: AttributeValueSerializer})
    def post(self, request: Request, product_id: int) -> Response:
        product = get_object_or_404(Product, pk=product_id)
        code = str(request.data.get("code", "")).strip()
        if not code:
            return Response({"detail": "Attribute code is required."}, status=400)
        try:
            av = services.set_product_attribute(
                product=product,
                code=code,
                name=str(request.data.get("name", "")),
                value=request.data.get("value"),
                unit=str(request.data.get("unit", "")),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(AttributeValueSerializer(av).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, product_id: int) -> Response:
        product = get_object_or_404(Product, pk=product_id)
        code = str(request.query_params.get("code", "")).strip()
        deleted, _ = AttributeValue.objects.filter(
            product=product, definition__code=code
        ).delete()
        if not deleted:
            return Response({"detail": "Attribute value not found."}, status=404)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminVariantAttributeValueView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=VariantAttributeValueSerializer(many=True))
    def get(self, request: Request, variant_id: int) -> Response:
        variant = get_object_or_404(ProductVariant, pk=variant_id)
        vals = VariantAttributeValue.objects.filter(variant=variant).select_related("attribute")
        return Response(VariantAttributeValueSerializer(vals, many=True).data)

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: VariantAttributeValueSerializer})
    def post(self, request: Request, variant_id: int) -> Response:
        variant = get_object_or_404(ProductVariant, pk=variant_id)
        code = str(request.data.get("code", "")).strip()
        if not code:
            return Response({"detail": "Attribute code is required."}, status=400)
        try:
            vv = services.set_variant_attribute(
                variant=variant,
                code=code,
                value=request.data.get("value"),
                name=str(request.data.get("name", "")),
                unit=str(request.data.get("unit", "")),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(VariantAttributeValueSerializer(vv).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, variant_id: int) -> Response:
        variant = get_object_or_404(ProductVariant, pk=variant_id)
        code = str(request.query_params.get("code", "")).strip()
        deleted, _ = VariantAttributeValue.objects.filter(
            variant=variant, attribute__code=code
        ).delete()
        if not deleted:
            return Response({"detail": "Variant attribute value not found."}, status=404)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CompatibilityTypeListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=CompatibilityTypeSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = CompatibilityType.objects.filter(is_active=True).order_by("name")
        return Response(CompatibilityTypeSerializer(qs, many=True).data)


class ProductCompatibleListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, slug: str) -> Response:
        product = get_object_or_404(
            services.public_products()
            .select_related("brand", "category")
            .prefetch_related("variants", "attributes__definition"),
            slug=slug,
        )
        bundle = compatibility_services.get_product_compatibility_bundle(product)
        kind = str(request.query_params.get("kind", "")).strip()
        if kind in {"materials", "accessories", "spare_parts"}:
            return Response({kind: bundle[kind]})
        return Response(bundle)


class CompatibilityCheckView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        src_slug = str(request.query_params.get("source_product", "")).strip()
        tgt_slug = str(request.query_params.get("target_product", "")).strip()
        src_sku = str(request.query_params.get("source_sku", "")).strip()
        tgt_sku = str(request.query_params.get("target_sku", "")).strip()

        src_variant = (
            ProductVariant.objects.select_related("product")
            .filter(sku=src_sku, is_active=True)
            .first()
            if src_sku
            else None
        )
        tgt_variant = (
            ProductVariant.objects.select_related("product")
            .filter(sku=tgt_sku, is_active=True)
            .first()
            if tgt_sku
            else None
        )
        src_product = (
            src_variant.product
            if src_variant
            else services.public_products().filter(slug=src_slug).first()
        )
        tgt_product = (
            tgt_variant.product
            if tgt_variant
            else services.public_products().filter(slug=tgt_slug).first()
        )
        if src_product is None or tgt_product is None:
            return Response(
                {"detail": "Both valid source and target products/SKUs are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        result = compatibility_services.check_compatibility(
            src_product,
            tgt_product,
            source_variant=src_variant,
            target_variant=tgt_variant,
        )
        return Response(
            {
                "source_product": src_product.slug,
                "target_product": tgt_product.slug,
                "source_sku": src_variant.sku if src_variant else None,
                "target_sku": tgt_variant.sku if tgt_variant else None,
                **result,
            }
        )


class AdminCompatibilityTypeListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=CompatibilityTypeSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(
            CompatibilityTypeSerializer(CompatibilityType.objects.all(), many=True).data
        )

    @extend_schema(
        request=CompatibilityTypeSerializer,
        responses={201: CompatibilityTypeSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = CompatibilityTypeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        return Response(CompatibilityTypeSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminProductCompatibilityListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    # APIView ignores pagination_class at runtime; drf_spectacular reads it to document
    # the paginated envelope that get() builds by hand with PageNumberPagination.
    pagination_class = PageNumberPagination

    @extend_schema(responses=ProductCompatibilitySerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = ProductCompatibility.objects.select_related(
            "source_product", "target_product", "compatibility_type"
        ).order_by("-updated_at")
        if sp := str(request.query_params.get("source_product", "")).strip():
            qs = qs.filter(source_product__slug=sp)
        if tp := str(request.query_params.get("target_product", "")).strip():
            qs = qs.filter(target_product__slug=tp)
        if ct := str(request.query_params.get("compatibility_type", "")).strip():
            qs = qs.filter(compatibility_type__code=ct)
        if vs := str(request.query_params.get("verification_status", "")).strip():
            qs = qs.filter(verification_status=vs)
        if pt := str(request.query_params.get("product_type", "")).strip():
            qs = qs.filter(
                Q(source_product__product_type=pt) | Q(target_product__product_type=pt)
            )
        if br := str(request.query_params.get("brand", "")).strip():
            qs = qs.filter(Q(source_product__brand__slug=br) | Q(target_product__brand__slug=br))
        if cat := str(request.query_params.get("category", "")).strip():
            qs = qs.filter(
                Q(source_product__category__slug=cat) | Q(target_product__category__slug=cat)
            )
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        items = list(page) if page is not None else list(qs)
        serializer = ProductCompatibilitySerializer(items, many=True)
        if page is not None:
            return paginator.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @extend_schema(
        request=ProductCompatibilitySerializer,
        responses={201: ProductCompatibilitySerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = ProductCompatibilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        compatibility_services.invalidate_compatibility_cache()
        return Response(
            ProductCompatibilitySerializer(obj).data,
            status=status.HTTP_201_CREATED,
        )


class AdminProductCompatibilityVerifyView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=ProductCompatibilitySerializer)
    def post(self, request: Request, compat_id: int) -> Response:
        link = get_object_or_404(ProductCompatibility, pk=compat_id)
        status_val = str(request.data.get("verification_status", "")).strip()
        if status_val not in {"pending", "verified", "rejected", "expired"}:
            return Response(
                {"detail": "Invalid verification_status."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        updated = compatibility_services.verify_product_compatibility(
            link,
            verification_status=status_val,
            verification_source=str(request.data.get("verification_source", "")).strip(),
            actor=request.user,
            notes=str(request.data.get("notes", "")).strip(),
        )
        return Response(ProductCompatibilitySerializer(updated).data)


class AdminVariantCompatibilityListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    # APIView ignores pagination_class at runtime; drf_spectacular reads it to document
    # the paginated envelope that get() builds by hand with PageNumberPagination.
    pagination_class = PageNumberPagination

    @extend_schema(responses=VariantCompatibilitySerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = VariantCompatibility.objects.select_related(
            "source_variant", "target_variant", "compatibility_type"
        ).order_by("-updated_at")
        if sku := str(request.query_params.get("sku", "")).strip():
            qs = qs.filter(Q(source_variant__sku=sku) | Q(target_variant__sku=sku))
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        items = list(page) if page is not None else list(qs)
        serializer = VariantCompatibilitySerializer(items, many=True)
        if page is not None:
            return paginator.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @extend_schema(
        request=VariantCompatibilitySerializer,
        responses={201: VariantCompatibilitySerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = VariantCompatibilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        compatibility_services.invalidate_compatibility_cache()
        return Response(
            VariantCompatibilitySerializer(obj).data,
            status=status.HTTP_201_CREATED,
        )


class AdminVariantCompatibilityVerifyView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=VariantCompatibilitySerializer)
    def post(self, request: Request, compat_id: int) -> Response:
        link = get_object_or_404(VariantCompatibility, pk=compat_id)
        status_val = str(request.data.get("verification_status", "")).strip()
        if status_val not in {"pending", "verified", "rejected", "expired"}:
            return Response(
                {"detail": "Invalid verification_status."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        updated = compatibility_services.verify_variant_compatibility(
            link,
            verification_status=status_val,
            verification_source=str(request.data.get("verification_source", "")).strip(),
            actor=request.user,
            notes=str(request.data.get("notes", "")).strip(),
        )
        return Response(VariantCompatibilitySerializer(updated).data)


class AdminCompatibilityRuleListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(responses=CompatibilityRuleSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = CompatibilityRule.objects.select_related("compatibility_type").all()
        return Response(CompatibilityRuleSerializer(qs, many=True).data)

    @extend_schema(
        request=CompatibilityRuleSerializer,
        responses={201: CompatibilityRuleSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = CompatibilityRuleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        compatibility_services.invalidate_compatibility_cache()
        return Response(CompatibilityRuleSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminCompatibilityRuleDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    @extend_schema(request=CompatibilityRuleSerializer, responses=CompatibilityRuleSerializer)
    def patch(self, request: Request, rule_id: int) -> Response:
        rule = get_object_or_404(CompatibilityRule, pk=rule_id)
        serializer = CompatibilityRuleSerializer(rule, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        compatibility_services.invalidate_compatibility_cache()
        return Response(serializer.data)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, rule_id: int) -> Response:
        rule = get_object_or_404(CompatibilityRule, pk=rule_id)
        rule.delete()
        compatibility_services.invalidate_compatibility_cache()
        return Response(status=status.HTTP_204_NO_CONTENT)
