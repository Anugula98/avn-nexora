from __future__ import annotations

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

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


class TicketAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketAttachment
        fields = ["id", "file_name", "content_type", "size_bytes", "sha256", "created_at"]
        read_only_fields = fields


class TicketMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketMessage
        fields = [
            "id",
            "sender",
            "sender_email",
            "direction",
            "body",
            "email_message_id",
            "created_at",
        ]
        read_only_fields = fields


class SupportTicketSerializer(serializers.ModelSerializer):
    messages = serializers.SerializerMethodField()
    attachments = TicketAttachmentSerializer(many=True, read_only=True)

    class Meta:
        model = SupportTicket
        fields = [
            "id",
            "ticket_number",
            "customer",
            "customer_email",
            "subject",
            "category",
            "priority",
            "status",
            "order_id",
            "product_id",
            "serial_number",
            "warranty_claim_id",
            "assigned_to",
            "first_response_due_at",
            "resolution_due_at",
            "first_responded_at",
            "resolved_at",
            "sla_first_response_breached",
            "sla_resolution_breached",
            "created_at",
            "updated_at",
            "messages",
            "attachments",
        ]
        read_only_fields = fields

    @extend_schema_field(TicketMessageSerializer(many=True))
    def get_messages(self, obj: SupportTicket) -> list[dict[str, object]]:
        include_internal = bool(self.context.get("include_internal", False))
        qs = obj.messages.all()
        if not include_internal:
            qs = qs.exclude(direction=TicketMessage.DIR_INTERNAL)
        return list(TicketMessageSerializer(qs, many=True).data)


class CreateTicketSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=200)
    category = serializers.ChoiceField(choices=SupportTicket.CATEGORY_CHOICES)
    priority = serializers.ChoiceField(
        choices=SupportTicket.PRIORITY_CHOICES,
        default=SupportTicket.PRIO_MEDIUM,
        required=False,
    )
    body = serializers.CharField()
    order_id = serializers.IntegerField(required=False, allow_null=True)
    product_id = serializers.IntegerField(required=False, allow_null=True)
    serial_number = serializers.CharField(
        max_length=100, required=False, allow_blank=True, default=""
    )
    warranty_claim_id = serializers.IntegerField(required=False, allow_null=True)


class TicketReplySerializer(serializers.Serializer):
    body = serializers.CharField()
    direction = serializers.ChoiceField(
        choices=TicketMessage.DIRECTION_CHOICES,
        default=TicketMessage.DIR_INBOUND,
        required=False,
    )
    status = serializers.ChoiceField(
        choices=SupportTicket.STATUS_CHOICES, required=False, allow_null=True
    )


class InboundEmailSerializer(serializers.Serializer):
    from_email = serializers.EmailField()
    subject = serializers.CharField(max_length=300)
    body = serializers.CharField()
    email_message_id = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )


class CannedReplySerializer(serializers.ModelSerializer):
    class Meta:
        model = CannedReply
        fields = ["id", "title", "category", "body", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class TicketAssignmentRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketAssignmentRule
        fields = ["id", "category", "assignee", "is_active"]
        read_only_fields = ["id"]


class ServiceRequestStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceRequestStatusHistory
        fields = ["id", "from_status", "to_status", "note", "created_at"]
        read_only_fields = fields


class ServiceRequestSerializer(serializers.ModelSerializer):
    history = ServiceRequestStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = ServiceRequest
        fields = [
            "id",
            "request_number",
            "customer",
            "customer_email",
            "service_type",
            "printer_model",
            "serial_number",
            "issue_description",
            "preferred_date",
            "scheduled_at",
            "assigned_to",
            "status",
            "quoted_amount_inr",
            "quote_notes",
            "is_paid",
            "created_at",
            "updated_at",
            "history",
        ]
        read_only_fields = fields


class CreateServiceRequestSerializer(serializers.Serializer):
    service_type = serializers.ChoiceField(choices=ServiceRequest.SERVICE_TYPE_CHOICES)
    printer_model = serializers.CharField(max_length=150)
    serial_number = serializers.CharField(
        max_length=100, required=False, allow_blank=True, default=""
    )
    issue_description = serializers.CharField()
    preferred_date = serializers.DateField(required=False, allow_null=True)


class TransitionServiceRequestSerializer(serializers.Serializer):
    to_status = serializers.ChoiceField(choices=ServiceRequest.STATUS_CHOICES)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    scheduled_at = serializers.DateTimeField(required=False, allow_null=True)
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True)
    quoted_amount_inr = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )
    quote_notes = serializers.CharField(required=False, allow_blank=True, default="")
    is_paid = serializers.BooleanField(required=False, allow_null=True)


class HelpArticleSerializer(serializers.ModelSerializer):
    topic_name = serializers.CharField(source="topic.name", read_only=True, default="")
    topic_icon = serializers.CharField(source="topic.icon", read_only=True, default="")

    class Meta:
        model = HelpArticle
        fields = [
            "id",
            "title",
            "slug",
            "category",
            "topic_name",
            "topic_icon",
            "summary",
            "body",
            "is_faq",
            "is_published",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
