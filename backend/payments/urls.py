from django.conf import settings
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

# The fake checkout exists only in the end-to-end stack (config.settings.e2e).
if getattr(settings, "E2E", False):
    from payments.e2e import E2ESimulatePaymentView

    urlpatterns.append(
        path(
            "payments/e2e/simulate/",
            E2ESimulatePaymentView.as_view(),
            name="payment-e2e-simulate",
        )
    )
