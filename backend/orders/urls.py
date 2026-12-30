from django.urls import path

from orders import views

urlpatterns = [
    path("orders/", views.CustomerOrderListView.as_view(), name="order-list"),
    path("admin/orders/", views.AdminOrderListView.as_view(), name="admin-order-list"),
    path(
        "admin/orders/<int:order_id>/",
        views.AdminOrderDetailView.as_view(),
        name="admin-order-detail",
    ),
    path("orders/unpaid/", views.UnpaidOrderView.as_view(), name="order-unpaid"),
    path(
        "orders/unpaid/back-to-cart/",
        views.UnpaidOrderToCartView.as_view(),
        name="order-unpaid-to-cart",
    ),
    path(
        "orders/<str:order_number>/",
        views.OrderDetailLookupView.as_view(),
        name="order-detail-lookup",
    ),
    path(
        "orders/<str:order_number>/cancel/",
        views.OrderCancelView.as_view(),
        name="order-cancel",
    ),
    path(
        "orders/<str:order_number>/address/",
        views.OrderAddressView.as_view(),
        name="order-address",
    ),
    path(
        "admin/orders/<int:order_id>/transition/",
        views.AdminOrderTransitionView.as_view(),
        name="admin-order-transition",
    ),
]
