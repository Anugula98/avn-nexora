from django.urls import path

from checkout import views

urlpatterns = [
    path(
        "checkout/sessions/",
        views.CheckoutSessionCreateView.as_view(),
        name="checkout-session-create",
    ),
    path(
        "checkout/sessions/<str:session_token>/confirm/",
        views.CheckoutSessionConfirmView.as_view(),
        name="checkout-session-confirm",
    ),
    path(
        "admin/checkout/seller-settings/",
        views.AdminSellerSettingsView.as_view(),
        name="admin-seller-settings",
    ),
]
