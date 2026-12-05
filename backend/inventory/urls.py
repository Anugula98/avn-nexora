from django.urls import path

from inventory import views

urlpatterns = [
    path(
        "admin/inventory/warehouses/",
        views.AdminWarehouseListCreateView.as_view(),
        name="admin-warehouses",
    ),
    path(
        "admin/inventory/suppliers/",
        views.AdminSupplierListCreateView.as_view(),
        name="admin-suppliers",
    ),
    path("admin/inventory/stock/", views.AdminStockListAdjustView.as_view(), name="admin-stock"),
    path(
        "admin/inventory/movements/",
        views.AdminStockMovementListView.as_view(),
        name="admin-movements",
    ),
]
