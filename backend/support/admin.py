from typing import Any

from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.core.exceptions import ValidationError
from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.utils import timezone
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline

from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, ReadOnlyInlineMixin, StaffRBACMixin
from common.private_files import private_file_link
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


class TicketMessageInline(ReadOnlyInlineMixin, TabularInline):
    model = TicketMessage
    extra = 0
    fields = ("direction", "sender_email", "body", "created_at")
    readonly_fields = fields


class TicketWorkFilter(admin.SimpleListFilter):
    title = "needs work"
    parameter_name = "work"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [
            ("mine", "Assigned to me, open"),
            ("unassigned", "Open, nobody assigned"),
            ("late", "Open and past a deadline"),
        ]

    def queryset(
        self, request: HttpRequest, queryset: QuerySet[SupportTicket]
    ) -> QuerySet[SupportTicket]:
        if self.value() not in ("mine", "unassigned", "late"):
            return queryset
        still_open = queryset.exclude(
            status__in=(SupportTicket.STATUS_RESOLVED, SupportTicket.STATUS_CLOSED)
        )
        if self.value() == "mine":
            return still_open.filter(assigned_to_id=request.user.pk)
        if self.value() == "unassigned":
            return still_open.filter(assigned_to__isnull=True)
        now = timezone.now()
        return still_open.filter(
            Q(first_responded_at__isnull=True, first_response_due_at__lt=now)
            | Q(resolution_due_at__lt=now)
        )


@admin.register(SupportTicket)
class SupportTicketAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_support",)
    editable_fields = ("category", "priority", "assigned_to")
    list_display = (
        "ticket_number",
        "customer_email",
        "subject",
        "assigned_to",
        "category",
        "priority",
        "status",
        "sla_first_response_breached",
        "sla_resolution_breached",
        "created_at",
    )
    list_filter = (
        TicketWorkFilter,
        "status",
        "priority",
        "category",
        "sla_first_response_breached",
    )
    search_fields = ("ticket_number", "customer_email", "subject", "serial_number")
    list_select_related = ("assigned_to",)
    inlines = [TicketMessageInline]
    actions = [
        *CSVAdminMixin.actions,
        "reply_ticket_action",
        "start_tickets_action",
        "resolve_tickets_action",
        "close_tickets_action",
    ]

    @admin.action(description="Reply to selected ticket", permissions=["manage_support"])
    def reply_ticket_action(
        self, request: HttpRequest, queryset: QuerySet[SupportTicket]
    ) -> HttpResponse | None:
        from support.services import reply_to_ticket

        selected = request.POST.getlist(ACTION_CHECKBOX_NAME)
        if len(selected) != 1 or queryset.count() > 1:
            messages.error(request, "Select a single support ticket to reply to.")
            return None
        ticket = (
            self.get_queryset(request)
            .prefetch_related("messages")
            .filter(pk=selected[0])
            .first()
        )
        if ticket is None:
            messages.error(request, "That ticket no longer exists.")
            return None
        if request.POST.get("apply"):
            body = (request.POST.get("body") or "").strip()
            is_internal = request.POST.get("is_internal") == "1"
            try:
                reply_to_ticket(
                    ticket=ticket,
                    actor=request.user,
                    body=body,
                    direction=(
                        TicketMessage.DIR_INTERNAL if is_internal else TicketMessage.DIR_OUTBOUND
                    ),
                )
            except (ValidationError, PermissionError) as exc:
                messages.error(request, f"Ticket {ticket.ticket_number}: {exc}")
                return None
            note_type = "internal note" if is_internal else "reply"
            messages.success(
                request,
                f"Ticket {ticket.ticket_number}: {note_type} saved.",
            )
            return None
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "ticket": ticket,
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "title": f"Reply to {ticket.ticket_number}",
        }
        return TemplateResponse(request, "admin/support/reply_ticket.html", context)

    def _set_status(
        self, request: HttpRequest, queryset: QuerySet[SupportTicket], status: str
    ) -> None:
        from support.services import set_ticket_status

        tickets = list(queryset.exclude(status=status))
        for ticket in tickets:
            set_ticket_status(ticket=ticket, actor=request.user, status=status)
        label = dict(SupportTicket.STATUS_CHOICES)[status].lower()
        messages.success(request, f"Marked {len(tickets)} ticket(s) as {label}.")

    @admin.action(description="Mark selected tickets in progress", permissions=["manage_support"])
    def start_tickets_action(
        self, request: HttpRequest, queryset: QuerySet[SupportTicket]
    ) -> None:
        self._set_status(request, queryset, SupportTicket.STATUS_IN_PROGRESS)

    @admin.action(description="Mark selected tickets resolved", permissions=["manage_support"])
    def resolve_tickets_action(
        self, request: HttpRequest, queryset: QuerySet[SupportTicket]
    ) -> None:
        self._set_status(request, queryset, SupportTicket.STATUS_RESOLVED)

    @admin.action(description="Close selected tickets", permissions=["manage_support"])
    def close_tickets_action(
        self, request: HttpRequest, queryset: QuerySet[SupportTicket]
    ) -> None:
        self._set_status(request, queryset, SupportTicket.STATUS_CLOSED)


@admin.register(TicketMessage)
class TicketMessageAdmin(LockedRecordsMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("ticket", "direction", "sender_email", "created_at")
    list_filter = ("direction",)
    search_fields = ("ticket__ticket_number", "sender_email", "body")


@admin.register(TicketAttachment)
class TicketAttachmentAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("ticket", "file_name", "size_bytes", "created_at", "open_file")

    @admin.display(description="File")
    def open_file(self, obj: TicketAttachment) -> str:
        link = private_file_link("support-attachment-download", obj.pk)
        return format_html('<a href="{}">Download</a>', link["download_url"])


@admin.register(CannedReply)
class CannedReplyAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("title", "category", "is_active")
    list_editable = ("is_active",)
    list_filter = ("category", "is_active")
    search_fields = ("title", "body")


@admin.register(TicketAssignmentRule)
class TicketAssignmentRuleAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("category", "assignee", "is_active")
    list_editable = ("is_active",)
    search_fields = ("category", "assignee__email")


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
    search_fields = (
        "request_number",
        "customer__email",
        "printer_model",
        "serial_number",
    )


@admin.register(ServiceRequestStatusHistory)
class ServiceRequestStatusHistoryAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("service_request", "from_status", "to_status", "created_at")


@admin.register(HelpArticle)
class HelpArticleAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("title", "category", "topic", "position", "is_faq", "is_published")
    list_editable = ("position", "is_faq", "is_published")
    list_select_related = ("topic",)
    list_filter = ("category", "is_faq", "is_published")
    search_fields = ("title", "body")
