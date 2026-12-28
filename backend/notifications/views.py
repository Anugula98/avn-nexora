from __future__ import annotations

from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from audit.services import record_audit_event
from common.ratelimit import get_client_ip
from notifications.models import EmailTemplate, NotificationLog
from notifications.services import template_problem


class AdminEmailTemplateListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        templates = EmailTemplate.objects.all()
        return Response(
            [
                {
                    "id": t.pk,
                    "event_key": t.event_key,
                    "subject_template": t.subject_template,
                    "body_template": t.body_template,
                    "is_active": t.is_active,
                }
                for t in templates
            ]
        )


class AdminEmailTemplateDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_content"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    @transaction.atomic
    def patch(self, request: Request, event_key: str) -> Response:
        tpl = get_object_or_404(EmailTemplate, event_key=event_key)
        old_subj = tpl.subject_template
        if "subject_template" in request.data:
            tpl.subject_template = str(request.data["subject_template"])
        if "body_template" in request.data:
            tpl.body_template = str(request.data["body_template"])
        for name in ("subject_template", "body_template"):
            if problem := template_problem(getattr(tpl, name)):
                return Response({name: [problem]}, status=status.HTTP_400_BAD_REQUEST)
        if "is_active" in request.data:
            tpl.is_active = bool(request.data["is_active"])
        tpl.save()
        record_audit_event(
            action="update",
            model_name="notifications.EmailTemplate",
            object_id=tpl.event_key,
            actor=request.user,
            old_values={"subject_template": old_subj},
            new_values={"subject_template": tpl.subject_template, "is_active": tpl.is_active},
            ip_address=get_client_ip(request),
        )
        return Response(
            {
                "event_key": tpl.event_key,
                "subject_template": tpl.subject_template,
                "body_template": tpl.body_template,
                "is_active": tpl.is_active,
            },
            status=status.HTTP_200_OK,
        )


class AdminNotificationLogListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        logs = NotificationLog.objects.all()[:100]
        return Response(
            [
                {
                    "id": log.pk,
                    "channel": log.channel,
                    "event_key": log.event_key,
                    "recipient": log.recipient,
                    "status": log.status,
                    "created_at": log.created_at.isoformat(),
                }
                for log in logs
            ]
        )
