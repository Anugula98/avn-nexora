from django.urls import path

from promotions import views

urlpatterns = [
    path("promotions/validate/", views.ValidateCouponView.as_view(), name="promotions-validate"),
    path(
        "admin/promotions/coupons/",
        views.AdminCouponListCreateView.as_view(),
        name="admin-coupons",
    ),
    path(
        "admin/promotions/coupons/<int:coupon_id>/",
        views.AdminCouponDetailView.as_view(),
        name="admin-coupon-detail",
    ),
]
