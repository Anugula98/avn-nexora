from django.contrib import admin
from unfold.admin import ModelAdmin

from common.admin_mixins import CSVAdminMixin
from support.models import (
    CannedReply,
    HelpArticle,
    ServiceRequest,
    ServiceRequestStatusHistory,
    SupportTicket,
    TicketAssignmentRule,
    TicketAttachment,
    TicketMessage,
)


@admin.register(SupportTicket)
class SupportTicketAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "ticket_number",
        "customer_email",
        "category",
        "priority",
        "status",
        "sla_first_response_breached",
        "sla_resolution_breached",
        "created_at",
    )
    list_filter = ("category", "priority", "status", "sla_first_response_breached")
    search_fields = ("ticket_number", "customer_email", "subject", "serial_number")


@admin.register(TicketMessage)
class TicketMessageAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("ticket", "direction", "sender_email", "created_at")
    list_filter = ("direction",)


@admin.register(TicketAttachment)
class TicketAttachmentAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("ticket", "file_name", "size_bytes", "created_at")


@admin.register(CannedReply)
class CannedReplyAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("title", "category", "is_active")


@admin.register(TicketAssignmentRule)
class TicketAssignmentRuleAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("category", "assignee", "is_active")


@admin.register(ServiceRequest)
class ServiceRequestAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "request_number",
        "service_type",
        "printer_model",
        "status",
        "quoted_amount_inr",
        "created_at",
    )
    list_filter = ("service_type", "status", "is_paid")


@admin.register(ServiceRequestStatusHistory)
class ServiceRequestStatusHistoryAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("service_request", "from_status", "to_status", "created_at")


@admin.register(HelpArticle)
class HelpArticleAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("title", "category", "is_faq", "is_published")
    list_filter = ("category", "is_faq", "is_published")
    search_fields = ("title", "body")
