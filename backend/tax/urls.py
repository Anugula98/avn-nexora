from django.urls import path

from tax import views

urlpatterns = [
    path("tax/jurisdictions/", views.TaxJurisdictionListView.as_view(), name="tax-jurisdictions"),
    path("tax/validate-gstin/", views.GSTINValidateView.as_view(), name="tax-validate-gstin"),
    path("tax/estimate/", views.TaxEstimateView.as_view(), name="tax-estimate"),
    path(
        "tax/products/<slug:slug>/",
        views.ProductTaxResolveView.as_view(),
        name="tax-product-resolve",
    ),
    path(
        "admin/tax/categories/",
        views.AdminTaxCategoryListCreateView.as_view(),
        name="admin-tax-categories",
    ),
    path("admin/tax/rates/", views.AdminTaxRateListCreateView.as_view(), name="admin-tax-rates"),
    path("admin/tax/hsn/", views.AdminHSNCodeListCreateView.as_view(), name="admin-tax-hsn"),
    path("admin/tax/sac/", views.AdminSACCodeListCreateView.as_view(), name="admin-tax-sac"),
    path(
        "admin/tax/product-mappings/",
        views.AdminProductTaxMappingListCreateView.as_view(),
        name="admin-tax-product-mappings",
    ),
    path(
        "admin/tax/variant-mappings/",
        views.AdminVariantTaxMappingListCreateView.as_view(),
        name="admin-tax-variant-mappings",
    ),
    path("admin/tax/rules/", views.AdminTaxRuleListCreateView.as_view(), name="admin-tax-rules"),
    path(
        "admin/tax/verify/<str:kind>/<int:obj_id>/",
        views.AdminTaxVerifyView.as_view(),
        name="admin-tax-verify",
    ),
    path("admin/tax/reports/", views.AdminTaxReportsView.as_view(), name="admin-tax-reports"),
]
