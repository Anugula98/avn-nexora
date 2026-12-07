from django.urls import path

from catalog import views

urlpatterns = [
    path("catalog/brands/", views.BrandListView.as_view(), name="catalog-brands"),
    path("catalog/categories/", views.CategoryListView.as_view(), name="catalog-categories"),
    path("catalog/products/", views.ProductListView.as_view(), name="catalog-products"),
    path("catalog/facets/", views.ProductFacetsView.as_view(), name="catalog-facets"),
    path(
        "catalog/products/<slug:slug>/",
        views.ProductDetailView.as_view(),
        name="catalog-product-detail",
    ),
    path(
        "catalog/search/suggestions/",
        views.SearchSuggestionsView.as_view(),
        name="catalog-search-suggestions",
    ),
    path("catalog/compare/", views.ProductCompareView.as_view(), name="catalog-compare"),
    path("admin/catalog/brands/", views.AdminBrandListCreateView.as_view(), name="admin-brands"),
    path(
        "admin/catalog/categories/",
        views.AdminCategoryListCreateView.as_view(),
        name="admin-categories",
    ),
    path(
        "admin/catalog/products/",
        views.AdminProductListCreateView.as_view(),
        name="admin-products",
    ),
    path(
        "admin/catalog/products/import-csv/",
        views.AdminProductCSVImportView.as_view(),
        name="admin-products-import-csv",
    ),
    path(
        "admin/catalog/products/export-csv/",
        views.AdminProductCSVExportView.as_view(),
        name="admin-products-export-csv",
    ),
    path(
        "admin/catalog/products/<int:product_id>/",
        views.AdminProductDetailView.as_view(),
        name="admin-product-detail",
    ),
    path(
        "admin/catalog/products/<int:product_id>/variants/",
        views.AdminVariantCreateView.as_view(),
        name="admin-variant-create",
    ),
    path(
        "admin/catalog/products/<int:product_id>/media/",
        views.AdminProductMediaUploadView.as_view(),
        name="admin-product-media",
    ),
]
