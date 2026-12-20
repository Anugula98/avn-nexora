from django.urls import path

from labelprint import views

urlpatterns = [
    path("labelprint/agents/", views.AgentListCreateView.as_view(), name="print-agents"),
    path(
        "labelprint/agents/<int:pk>/revoke/",
        views.AgentRevokeView.as_view(),
        name="print-agent-revoke",
    ),
    path("labelprint/signing-key/", views.SigningKeyView.as_view(), name="print-signing-key"),
    path("labelprint/printers/", views.LabelPrinterListCreateView.as_view(), name="label-printers"),
    path(
        "labelprint/printers/<int:pk>/",
        views.LabelPrinterDetailView.as_view(),
        name="label-printer",
    ),
    path("labelprint/tasks/", views.TaskListCreateView.as_view(), name="print-tasks"),
    path(
        "labelprint/tasks/<int:pk>/cancel/",
        views.TaskCancelView.as_view(),
        name="print-task-cancel",
    ),
    path("labelprint/agent/enrol/", views.AgentEnrolView.as_view(), name="print-agent-enrol"),
    path("labelprint/agent/whoami/", views.AgentWhoAmIView.as_view(), name="print-agent-whoami"),
    path("labelprint/agent/tasks/", views.AgentPollView.as_view(), name="print-agent-poll"),
    path(
        "labelprint/agent/tasks/<int:pk>/result/",
        views.AgentResultView.as_view(),
        name="print-agent-result",
    ),
]
