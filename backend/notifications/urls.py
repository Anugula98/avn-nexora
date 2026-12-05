from django.urls import path

from notifications import views

urlpatterns = [
    path(
        "admin/notifications/templates/",
        views.AdminEmailTemplateListView.as_view(),
        name="admin-notification-templates",
    ),
    path(
        "admin/notifications/templates/<str:event_key>/",
        views.AdminEmailTemplateDetailView.as_view(),
        name="admin-notification-template-detail",
    ),
    path(
        "admin/notifications/logs/",
        views.AdminNotificationLogListView.as_view(),
        name="admin-notification-logs",
    ),
]
