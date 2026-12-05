from django.urls import path

from pricing.views import AdminPricingVersionListCreateView, PriceEstimateView

urlpatterns = [
    path("pricing/estimate/", PriceEstimateView.as_view(), name="pricing-estimate"),
    path(
        "pricing/admin/versions/",
        AdminPricingVersionListCreateView.as_view(),
        name="pricing-admin-versions",
    ),
]
