from django.urls import path

from invoices import views

urlpatterns = [
    path("invoices/", views.CustomerInvoiceListView.as_view(), name="customer-invoices"),
    path(
        "invoices/<int:invoice_id>/download-link/",
        views.InvoiceDownloadLinkView.as_view(),
        name="invoice-download-link",
    ),
    path(
        "invoices/download/",
        views.InvoiceDownloadFileView.as_view(),
        name="invoice-download-file",
    ),
    path(
        "admin/invoices/gst-summary/",
        views.AdminGSTSummaryView.as_view(),
        name="admin-gst-summary",
    ),
    path(
        "admin/invoices/export-csv/",
        views.AdminInvoiceRegisterCSVView.as_view(),
        name="admin-invoices-csv",
    ),
]
