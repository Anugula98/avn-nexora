from django.urls import path

from support.views import (
    AdminAssignmentRuleListCreateView,
    AdminCannedReplyListCreateView,
    AdminHelpArticleCreateView,
    AdminSLACheckView,
    AdminSupportReportView,
    AdminTicketAssignView,
    AdminTicketListView,
    CustomerServiceRequestListCreateView,
    CustomerTicketDetailView,
    CustomerTicketListCreateView,
    HelpArticleListView,
    HelpArticleSuggestView,
    InboundEmailWebhookView,
    ServiceRequestDetailView,
    ServiceRequestTransitionView,
    TicketAttachmentDownloadView,
    TicketAttachmentLinkView,
    TicketAttachmentUploadView,
    TicketReplyView,
)

urlpatterns = [
    path("support/tickets/", CustomerTicketListCreateView.as_view(), name="support-tickets"),
    path(
        "support/tickets/<uuid:ticket_id>/",
        CustomerTicketDetailView.as_view(),
        name="support-ticket-detail",
    ),
    path(
        "support/tickets/<uuid:ticket_id>/reply/",
        TicketReplyView.as_view(),
        name="support-ticket-reply",
    ),
    path(
        "support/tickets/<uuid:ticket_id>/attachments/",
        TicketAttachmentUploadView.as_view(),
        name="support-ticket-attachments",
    ),
    path(
        "support/attachments/<int:attachment_id>/download-link/",
        TicketAttachmentLinkView.as_view(),
        name="support-attachment-link",
    ),
    path(
        "support/attachments/<int:attachment_id>/download/",
        TicketAttachmentDownloadView.as_view(),
        name="support-attachment-download",
    ),
    path(
        "support/inbound-email/",
        InboundEmailWebhookView.as_view(),
        name="support-inbound-email",
    ),
    path("support/admin/tickets/", AdminTicketListView.as_view(), name="support-admin-tickets"),
    path(
        "support/admin/tickets/<uuid:ticket_id>/assign/",
        AdminTicketAssignView.as_view(),
        name="support-admin-ticket-assign",
    ),
    path("support/admin/sla-check/", AdminSLACheckView.as_view(), name="support-admin-sla-check"),
    path(
        "support/admin/canned-replies/",
        AdminCannedReplyListCreateView.as_view(),
        name="support-admin-canned-replies",
    ),
    path(
        "support/admin/assignment-rules/",
        AdminAssignmentRuleListCreateView.as_view(),
        name="support-admin-assignment-rules",
    ),
    path(
        "support/service-requests/",
        CustomerServiceRequestListCreateView.as_view(),
        name="support-service-requests",
    ),
    path(
        "support/service-requests/<uuid:request_id>/",
        ServiceRequestDetailView.as_view(),
        name="support-service-request-detail",
    ),
    path(
        "support/service-requests/<uuid:request_id>/transition/",
        ServiceRequestTransitionView.as_view(),
        name="support-service-request-transition",
    ),
    path("support/kb/", HelpArticleListView.as_view(), name="support-kb"),
    path("support/kb/suggest/", HelpArticleSuggestView.as_view(), name="support-kb-suggest"),
    path(
        "support/admin/kb/",
        AdminHelpArticleCreateView.as_view(),
        name="support-admin-kb",
    ),
    path(
        "support/admin/reports/",
        AdminSupportReportView.as_view(),
        name="support-admin-reports",
    ),
]
