from django.urls import path

from returns import views

urlpatterns = [
    path("returns/", views.ReturnRequestCreateView.as_view(), name="returns-list-create"),
    path(
        "admin/returns/<int:return_id>/approve/",
        views.AdminReturnApproveView.as_view(),
        name="admin-return-approve",
    ),
    path(
        "admin/returns/<int:return_id>/inspect/",
        views.AdminReturnInspectView.as_view(),
        name="admin-return-inspect",
    ),
    path("warranty/register/", views.WarrantyRegisterView.as_view(), name="warranty-register"),
    path("warranty/claims/", views.WarrantyClaimView.as_view(), name="warranty-claim"),
]
