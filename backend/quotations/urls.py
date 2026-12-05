from django.urls import path

from quotations.views import (
    AdminQuoteListView,
    AdminQuoteRejectView,
    AdminQuoteReviewView,
    AdminQuoteSendView,
    CustomerQuoteAcceptView,
    CustomerQuoteCheckoutView,
    CustomerQuoteDetailView,
    CustomerQuoteListCreateView,
    CustomerQuoteRejectView,
    CustomerQuoteRevisionView,
)

urlpatterns = [
    path("quotations/", CustomerQuoteListCreateView.as_view(), name="quotations-list-create"),
    path("quotations/admin/", AdminQuoteListView.as_view(), name="quotations-admin-list"),
    path(
        "quotations/admin/<uuid:quote_id>/review/",
        AdminQuoteReviewView.as_view(),
        name="quotations-admin-review",
    ),
    path(
        "quotations/admin/<uuid:quote_id>/quote/",
        AdminQuoteSendView.as_view(),
        name="quotations-admin-send",
    ),
    path(
        "quotations/admin/<uuid:quote_id>/reject/",
        AdminQuoteRejectView.as_view(),
        name="quotations-admin-reject",
    ),
    path(
        "quotations/<uuid:quote_id>/", CustomerQuoteDetailView.as_view(), name="quotations-detail"
    ),
    path(
        "quotations/<uuid:quote_id>/accept/",
        CustomerQuoteAcceptView.as_view(),
        name="quotations-accept",
    ),
    path(
        "quotations/<uuid:quote_id>/request-revision/",
        CustomerQuoteRevisionView.as_view(),
        name="quotations-revision",
    ),
    path(
        "quotations/<uuid:quote_id>/reject/",
        CustomerQuoteRejectView.as_view(),
        name="quotations-reject",
    ),
    path(
        "quotations/<uuid:quote_id>/checkout/",
        CustomerQuoteCheckoutView.as_view(),
        name="quotations-checkout",
    ),
]
