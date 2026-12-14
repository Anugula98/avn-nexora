from __future__ import annotations

import secrets

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http.response import HttpResponseBase
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission, has_permission
from common.private_files import (
    PrivateFileLinkSerializer,
    check_private_file_token,
    private_file_link,
    private_file_response,
)
from support.models import (
    CannedReply,
    ServiceRequest,
    SupportTicket,
    TicketAssignmentRule,
    TicketAttachment,
    TicketMessage,
)
from support.serializers import (
    CannedReplySerializer,
    CreateServiceRequestSerializer,
    CreateTicketSerializer,
    HelpArticleSerializer,
    InboundEmailSerializer,
    ServiceRequestSerializer,
    SupportTicketSerializer,
    TicketAssignmentRuleSerializer,
    TicketAttachmentSerializer,
    TicketMessageSerializer,
    TicketReplySerializer,
    TransitionServiceRequestSerializer,
)
from support.services import (
    add_ticket_attachment,
    assert_service_request_access,
    assert_ticket_access,
    create_service_request,
    create_ticket,
    flag_sla_breaches,
    get_support_cockpit_report,
    ingest_inbound_email,
    list_customer_tickets,
    read_attachment,
    reply_to_ticket,
    search_help_articles,
    transition_service_request,
)

ATTACHMENT_DOWNLOAD = "support-attachment-download"


def _visible_attachment(request: Request, attachment_id: int) -> TicketAttachment:
    attachment = get_object_or_404(
        TicketAttachment.objects.select_related("ticket"), pk=attachment_id
    )
    try:
        assert_ticket_access(ticket=attachment.ticket, user=request.user)
    except PermissionError as exc:
        raise PermissionDenied(str(exc)) from exc
    return attachment


class CustomerTicketListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=SupportTicketSerializer(many=True))
    def get(self, request: Request) -> Response:
        tickets = list_customer_tickets(user=request.user)
        return Response(
            SupportTicketSerializer(tickets, many=True, context={"include_internal": False}).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=CreateTicketSerializer, responses={201: SupportTicketSerializer})
    def post(self, request: Request) -> Response:
        serializer = CreateTicketSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        ticket = create_ticket(
            customer=request.user,
            customer_email=getattr(request.user, "email", ""),
            subject=d["subject"],
            category=d["category"],
            priority=d.get("priority", SupportTicket.PRIO_MEDIUM),
            body=d["body"],
            order_id=d.get("order_id"),
            product_id=d.get("product_id"),
            serial_number=d.get("serial_number", ""),
            warranty_claim_id=d.get("warranty_claim_id"),
        )
        return Response(
            SupportTicketSerializer(ticket, context={"include_internal": False}).data,
            status=status.HTTP_201_CREATED,
        )


class CustomerTicketDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=SupportTicketSerializer)
    def get(self, request: Request, ticket_id: str) -> Response:
        ticket = get_object_or_404(SupportTicket, id=ticket_id)
        try:
            is_agent = assert_ticket_access(ticket=ticket, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(
            SupportTicketSerializer(ticket, context={"include_internal": is_agent}).data,
            status=status.HTTP_200_OK,
        )


class TicketReplyView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=TicketReplySerializer, responses={201: TicketMessageSerializer})
    def post(self, request: Request, ticket_id: str) -> Response:
        ticket = get_object_or_404(SupportTicket, id=ticket_id)
        serializer = TicketReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        direction = d.get("direction", TicketMessage.DIR_INBOUND)
        try:
            msg = reply_to_ticket(
                ticket=ticket,
                actor=request.user,
                body=d["body"],
                direction=direction,
                new_status=d.get("status"),
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(TicketMessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class TicketAttachmentUploadView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: TicketAttachmentSerializer})
    def post(self, request: Request, ticket_id: str) -> Response:
        ticket = get_object_or_404(SupportTicket, id=ticket_id)
        upload = request.FILES.get("file")
        if upload is None:
            return Response({"detail": "file is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            att = add_ticket_attachment(
                ticket=ticket,
                user=request.user,
                file_name=upload.name,
                payload=upload.read(),
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(TicketAttachmentSerializer(att).data, status=status.HTTP_201_CREATED)


class TicketAttachmentLinkView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=PrivateFileLinkSerializer)
    def get(self, request: Request, attachment_id: int) -> Response:
        attachment = _visible_attachment(request, attachment_id)
        return Response(private_file_link(ATTACHMENT_DOWNLOAD, attachment.pk))


class TicketAttachmentDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("token", str, required=True)], responses=OpenApiTypes.BINARY
    )
    def get(self, request: Request, attachment_id: int) -> HttpResponseBase:
        check_private_file_token(
            str(request.query_params.get("token", "")), ATTACHMENT_DOWNLOAD, attachment_id
        )
        attachment = _visible_attachment(request, attachment_id)
        try:
            content = read_attachment(attachment)
        except FileNotFoundError as exc:
            raise NotFound("The file is no longer available.") from exc
        return private_file_response(
            content, name=attachment.file_name, content_type=attachment.content_type
        )


class InboundEmailWebhookView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=InboundEmailSerializer, responses={201: TicketMessageSerializer})
    def post(self, request: Request) -> Response:
        expected_secret = getattr(settings, "SUPPORT_INBOUND_WEBHOOK_SECRET", "")
        provided_secret = request.headers.get("X-Support-Webhook-Secret", "")
        is_agent = bool(
            request.user
            and request.user.is_authenticated
            and has_permission(request.user, "accounts.manage_support")
        )
        secret_ok = bool(expected_secret) and secrets.compare_digest(
            provided_secret, expected_secret
        )
        if not (is_agent or secret_ok):
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)

        serializer = InboundEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        try:
            msg = ingest_inbound_email(
                from_email=d["from_email"],
                subject=d["subject"],
                body=d["body"],
                email_message_id=d.get("email_message_id", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(TicketMessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class AdminTicketListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_support"

    @extend_schema(responses=SupportTicketSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = SupportTicket.objects.all().prefetch_related("attachments")
        if status_q := request.query_params.get("status"):
            qs = qs.filter(status=status_q)
        if cat_q := request.query_params.get("category"):
            qs = qs.filter(category=cat_q)
        if request.query_params.get("breached") == "true":
            qs = qs.filter(sla_first_response_breached=True) | qs.filter(
                sla_resolution_breached=True
            )
        return Response(
            SupportTicketSerializer(qs, many=True, context={"include_internal": True}).data,
            status=status.HTTP_200_OK,
        )


class AdminTicketAssignView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_support"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=SupportTicketSerializer)
    def post(self, request: Request, ticket_id: str) -> Response:
        ticket = get_object_or_404(SupportTicket, id=ticket_id)
        assignee_id = request.data.get("assigned_to_id")
        ticket.assigned_to_id = int(assignee_id) if assignee_id is not None else None
        if new_status := request.data.get("status"):
            ticket.status = str(new_status)
        ticket.save(update_fields=["assigned_to", "status", "updated_at"])
        return Response(
            SupportTicketSerializer(ticket, context={"include_internal": True}).data,
            status=status.HTTP_200_OK,
        )


class AdminSLACheckView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_support"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        result = flag_sla_breaches()
        return Response(result, status=status.HTTP_200_OK)


class AdminCannedReplyListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_support"

    @extend_schema(responses=CannedReplySerializer(many=True))
    def get(self, request: Request) -> Response:
        replies = CannedReply.objects.filter(is_active=True)
        return Response(CannedReplySerializer(replies, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(request=CannedReplySerializer, responses={201: CannedReplySerializer})
    def post(self, request: Request) -> Response:
        serializer = CannedReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reply = serializer.save()
        return Response(CannedReplySerializer(reply).data, status=status.HTTP_201_CREATED)


class AdminAssignmentRuleListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_support"

    @extend_schema(responses=TicketAssignmentRuleSerializer(many=True))
    def get(self, request: Request) -> Response:
        rules = TicketAssignmentRule.objects.all()
        return Response(
            TicketAssignmentRuleSerializer(rules, many=True).data, status=status.HTTP_200_OK
        )

    @extend_schema(
        request=TicketAssignmentRuleSerializer, responses={201: TicketAssignmentRuleSerializer}
    )
    def post(self, request: Request) -> Response:
        serializer = TicketAssignmentRuleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rule, _ = TicketAssignmentRule.objects.update_or_create(
            category=serializer.validated_data["category"],
            defaults={
                "assignee": serializer.validated_data["assignee"],
                "is_active": serializer.validated_data.get("is_active", True),
            },
        )
        return Response(TicketAssignmentRuleSerializer(rule).data, status=status.HTTP_201_CREATED)


class CustomerServiceRequestListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=ServiceRequestSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = ServiceRequest.objects.filter(customer_id=request.user.pk).prefetch_related("history")
        return Response(ServiceRequestSerializer(qs, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(
        request=CreateServiceRequestSerializer, responses={201: ServiceRequestSerializer}
    )
    def post(self, request: Request) -> Response:
        serializer = CreateServiceRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        srv = create_service_request(
            customer=request.user,
            service_type=d["service_type"],
            printer_model=d["printer_model"],
            issue_description=d["issue_description"],
            serial_number=d.get("serial_number", ""),
            preferred_date=d.get("preferred_date"),
        )
        return Response(ServiceRequestSerializer(srv).data, status=status.HTTP_201_CREATED)


class ServiceRequestDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=ServiceRequestSerializer)
    def get(self, request: Request, request_id: str) -> Response:
        srv = get_object_or_404(ServiceRequest, id=request_id)
        try:
            assert_service_request_access(srv=srv, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(ServiceRequestSerializer(srv).data, status=status.HTTP_200_OK)


class ServiceRequestTransitionView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=TransitionServiceRequestSerializer, responses=ServiceRequestSerializer)
    def post(self, request: Request, request_id: str) -> Response:
        srv = get_object_or_404(ServiceRequest, id=request_id)
        serializer = TransitionServiceRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        try:
            updated = transition_service_request(
                srv=srv,
                to_status=d["to_status"],
                actor=request.user,
                note=d.get("note", ""),
                scheduled_at=d.get("scheduled_at"),
                assigned_to_id=d.get("assigned_to_id"),
                quoted_amount_inr=d.get("quoted_amount_inr"),
                quote_notes=d.get("quote_notes", ""),
                is_paid=d.get("is_paid"),
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ServiceRequestSerializer(updated).data, status=status.HTTP_200_OK)


class HelpArticleListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=HelpArticleSerializer(many=True))
    def get(self, request: Request) -> Response:
        articles = search_help_articles(
            query=request.query_params.get("q", ""),
            category=request.query_params.get("category", ""),
            faq_only=request.query_params.get("faq") == "true",
        )
        return Response(HelpArticleSerializer(articles, many=True).data, status=status.HTTP_200_OK)


class HelpArticleSuggestView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=HelpArticleSerializer(many=True))
    def get(self, request: Request) -> Response:
        articles = search_help_articles(
            query=request.query_params.get("q", ""),
            category=request.query_params.get("category", ""),
            limit=5,
        )
        return Response(HelpArticleSerializer(articles, many=True).data, status=status.HTTP_200_OK)


class AdminHelpArticleCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_support"

    @extend_schema(request=HelpArticleSerializer, responses={201: HelpArticleSerializer})
    def post(self, request: Request) -> Response:
        serializer = HelpArticleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        article = serializer.save()
        return Response(HelpArticleSerializer(article).data, status=status.HTTP_201_CREATED)


class AdminSupportReportView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_support"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(get_support_cockpit_report(actor=request.user), status=status.HTTP_200_OK)
