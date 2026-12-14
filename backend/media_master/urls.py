from django.urls import path

from media_master import views

urlpatterns = [
    path(
        "media/resolve/variant/<int:variant_id>/",
        views.PublicVariantMediaResolveView.as_view(),
        name="media-public-resolve-variant",
    ),
    path(
        "media/customer-upload/",
        views.CustomerPrivateMediaUploadView.as_view(),
        name="media-customer-upload",
    ),
    path(
        "admin/media/assets/",
        views.AdminMediaAssetListView.as_view(),
        name="admin-media-assets",
    ),
    path(
        "admin/media/assets/signed-upload/",
        views.AdminSignedUploadView.as_view(),
        name="admin-media-signed-upload",
    ),
    path(
        "admin/media/assets/register/",
        views.AdminRegisterAssetView.as_view(),
        name="admin-media-register",
    ),
    path(
        "admin/media/assets/<int:asset_id>/safe-delete/",
        views.AdminSafeDeleteAssetView.as_view(),
        name="admin-media-safe-delete",
    ),
    path(
        "admin/media/reports/",
        views.AdminMediaReportView.as_view(),
        name="admin-media-reports",
    ),
]
