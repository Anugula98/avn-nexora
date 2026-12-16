"""The API schema and Swagger UI. Production hides them (settings.API_DOCS_ENABLED)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.http import Http404
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.request import Request


class ApiSchemaView(SpectacularAPIView):
    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        if not settings.API_DOCS_ENABLED:
            raise Http404
        super().initial(request, *args, **kwargs)


class ApiDocsView(SpectacularSwaggerView):
    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        if not settings.API_DOCS_ENABLED:
            raise Http404
        super().initial(request, *args, **kwargs)
