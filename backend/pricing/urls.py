from django.urls import path

from pricing import master_views
from pricing.views import AdminPricingVersionListCreateView, PriceEstimateView

urlpatterns = [
    path("pricing/estimate/", PriceEstimateView.as_view(), name="pricing-estimate"),
    path(
        "pricing/admin/versions/",
        AdminPricingVersionListCreateView.as_view(),
        name="pricing-admin-versions",
    ),
    path("pricing/currencies/", master_views.CurrencyListView.as_view(), name="pricing-currencies"),
    path(
        "pricing/customer-groups/",
        master_views.PublicCustomerPriceGroupListView.as_view(),
        name="pricing-customer-groups",
    ),
    path("pricing/resolve/", master_views.SKUResolvePriceView.as_view(), name="pricing-resolve"),
    path(
        "admin/pricing/price-lists/",
        master_views.AdminPriceListListCreateView.as_view(),
        name="admin-pricing-lists",
    ),
    path(
        "admin/pricing/price-list-items/",
        master_views.AdminPriceListItemListCreateView.as_view(),
        name="admin-pricing-list-items",
    ),
    path(
        "admin/pricing/quantity-tiers/",
        master_views.AdminQuantityPriceTierListCreateView.as_view(),
        name="admin-pricing-tiers",
    ),
    path(
        "admin/pricing/cost-prices/",
        master_views.AdminCostPriceListCreateView.as_view(),
        name="admin-pricing-costs",
    ),
    path(
        "admin/pricing/history/",
        master_views.AdminPriceHistoryListView.as_view(),
        name="admin-pricing-history",
    ),
    path(
        "admin/pricing/rules/",
        master_views.AdminPricingRuleListCreateView.as_view(),
        name="admin-pricing-rules",
    ),
    path(
        "admin/pricing/exchange-rates/",
        master_views.AdminCurrencyExchangeRateListCreateView.as_view(),
        name="admin-pricing-exchange-rates",
    ),
    path(
        "admin/pricing/margins/",
        master_views.AdminMarginCalculatorView.as_view(),
        name="admin-pricing-margins",
    ),
]
