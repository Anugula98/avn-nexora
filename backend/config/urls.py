from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path
from django.views.generic import RedirectView
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.documents import urls as wagtaildocs_urls

from accounts.two_step import two_step_view
from common.api_docs import ApiDocsView, ApiSchemaView
from common.metrics import prometheus_metrics_view
from common.views import healthz, readyz, root_index
from editorial.api import api_router as wagtail_api_router
from editorial.storefront import (
    published_blog,
    published_editorial,
    published_services,
    published_storefront,
)
from labels.scan import scan_view
from notifications.unsubscribe import unsubscribe_view
from orders.oms import oms_detail_view, oms_list_view

urlpatterns = [
    path("", root_index, name="root-index"),
    path("favicon.ico", lambda _req: HttpResponse(status=204), name="favicon"),
    path("healthz", healthz, name="healthz"),
    path("readyz", readyz, name="readyz"),
    path("metrics", prometheus_metrics_view, name="prometheus-metrics"),
    path("admin/two-step/", two_step_view, name="staff-two-step"),
    path("admin/scan/", scan_view, name="admin-scan"),
    path("admin/", admin.site.urls),
    path("oms", RedirectView.as_view(url="/oms/", permanent=False)),
    path("oms/", oms_list_view, name="oms-list"),
    path("oms/<int:order_id>/", oms_detail_view, name="oms-detail"),
    path("cms-admin/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("api/v2/cms/storefront/", published_storefront, name="published-storefront"),
    path("api/v2/cms/services/", published_services, name="published-services"),
    path("api/v2/cms/landing/<slug:slug>/", published_editorial, name="published-editorial"),
    path("api/v2/cms/blog/", published_blog, name="published-blog"),
    path(
        "api/v2/cms/blog/<slug:slug>/",
        published_editorial,
        {"blog": True},
        name="published-post",
    ),
    path("api/v2/cms/", wagtail_api_router.urls),
    path("api/banners/", include("banners.urls")),
    path("api/schema/", ApiSchemaView.as_view(), name="api-schema"),
    path("api/docs/", ApiDocsView.as_view(url_name="api-schema"), name="api-docs"),
    path(
        "api/email/unsubscribe/<str:token>/", unsubscribe_view, name="email-unsubscribe"
    ),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("catalog.urls")),
    path("api/v1/", include("tax.urls")),
    path("api/v1/", include("inventory.urls")),
    path("api/v1/", include("cart.urls")),
    path("api/v1/", include("orders.urls")),
    path("api/v1/", include("promotions.urls")),
    path("api/v1/", include("checkout.urls")),
    path("api/v1/", include("payments.urls")),
    path("api/v1/", include("shipping.urls")),
    path("api/v1/", include("invoices.urls")),
    path("api/v1/", include("returns.urls")),
    path("api/v1/", include("notifications.urls")),
    path("api/v1/", include("printing.urls")),
    path("api/v1/", include("pricing.urls")),
    path("api/v1/", include("quotations.urls")),
    path("api/v1/", include("manufacturing.urls")),
    path("api/v1/", include("b2b.urls")),
    path("api/v1/", include("support.urls")),
    path("api/v1/", include("reviews.urls")),
    path("api/v1/", include("cms.urls")),
    path("api/v1/", include("media_master.urls")),
    path("api/v1/", include("labels.urls")),
    path("api/v1/", include("labelprint.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
