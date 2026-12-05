from django.urls import path

from shipping import views

urlpatterns = [
    path(
        "admin/shipping/shipments/",
        views.AdminShipmentCreateView.as_view(),
        name="admin-shipment-create",
    ),
    path("shipping/webhook/", views.ShippingWebhookView.as_view(), name="shipping-webhook"),
    path(
        "orders/<str:order_number>/tracking/",
        views.OrderTrackingView.as_view(),
        name="order-tracking",
    ),
]
