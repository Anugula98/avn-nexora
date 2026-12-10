from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from wagtail.api.v2.router import WagtailAPIRouter
from wagtail.api.v2.views import PagesAPIViewSet
from wagtail.documents.api.v2.views import DocumentsAPIViewSet
from wagtail.images.api.v2.views import ImagesAPIViewSet

# Wagtail's API v2 viewsets build their serializer from the request (fields=, type=), so
# drf_spectacular cannot introspect them. They are excluded from the OpenAPI document; their
# contract is Wagtail's documented v2 API (https://docs.wagtail.org/en/stable/advanced_topics/api/v2/).


@extend_schema(exclude=True)
class PublicPagesAPIViewSet(PagesAPIViewSet):
    permission_classes = [AllowAny]


@extend_schema(exclude=True)
class PublicImagesAPIViewSet(ImagesAPIViewSet):
    permission_classes = [AllowAny]


@extend_schema(exclude=True)
class PublicDocumentsAPIViewSet(DocumentsAPIViewSet):
    permission_classes = [AllowAny]


api_router = WagtailAPIRouter("wagtailapi")
api_router.register_endpoint("pages", PublicPagesAPIViewSet)
api_router.register_endpoint("images", PublicImagesAPIViewSet)
api_router.register_endpoint("documents", PublicDocumentsAPIViewSet)
