from django.urls import path

from payments import views

urlpatterns = [
    path(
        "payments/orders/<str:order_number>/initiate/",
        views.InitiatePaymentView.as_view(),
        name="payment-initiate",
    ),
    path("payments/verify/", views.VerifyPaymentView.as_view(), name="payment-verify"),
    path("payments/webhook/", views.PaymentWebhookView.as_view(), name="payment-webhook"),
    path(
        "admin/payments/reconciliation/",
        views.AdminReconciliationListView.as_view(),
        name="admin-payment-reconciliation",
    ),
]
