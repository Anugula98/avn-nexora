from django.urls import path

from labels import views

urlpatterns = [
    path("labels/templates/", views.TemplateListCreateView.as_view(), name="label-templates"),
    path("labels/templates/<int:pk>/", views.TemplateDetailView.as_view(), name="label-template"),
    path(
        "labels/templates/<int:pk>/draft/",
        views.TemplateDraftView.as_view(),
        name="label-template-draft",
    ),
    path(
        "labels/templates/<int:pk>/publish/",
        views.TemplatePublishView.as_view(),
        name="label-template-publish",
    ),
    path(
        "labels/templates/<int:pk>/preview/",
        views.TemplatePreviewView.as_view(),
        name="label-template-preview",
    ),
    path("labels/jobs/", views.JobCreateView.as_view(), name="label-jobs"),
    path("labels/jobs/<int:pk>/", views.JobDetailView.as_view(), name="label-job"),
    path("labels/jobs/<int:pk>/print/", views.JobPrintView.as_view(), name="label-job-print"),
    path("labels/jobs/<int:pk>/reprint/", views.JobReprintView.as_view(), name="label-job-reprint"),
    path("labels/variables/", views.LabelVariableListView.as_view(), name="label-variables"),
    path("labels/variants/", views.VariantSearchView.as_view(), name="label-variants"),
    path("labels/barcodes/lookup/", views.BarcodeLookupView.as_view(), name="label-barcode-lookup"),
    path("labels/barcodes/assign/", views.BarcodeAssignView.as_view(), name="label-barcode-assign"),
]
