"""API for the label print queue. Hidden (404) while the ``label_management`` flag is off.

Staff routes use RBAC (``manage_labels`` for agents and printers, ``print_labels`` to queue).
Agent routes use no session: every request must carry the agent's own signature.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from common.flags import flag_required
from common.ratelimit import get_client_ip, is_rate_limited
from labelprint import security, services
from labelprint.models import LabelPrinter, PrintAgent, PrintTask
from labelprint.serializers import (
    AgentCreatedSerializer,
    AgentCreateSerializer,
    AgentResultSerializer,
    AgentSerializer,
    AgentTaskSerializer,
    AgentWhoAmISerializer,
    EnrolledSerializer,
    EnrolSerializer,
    LabelPrinterSerializer,
    LabelPrinterUpdateSerializer,
    TaskCreateSerializer,
    TaskSerializer,
)
from labels import services as label_services
from labels.permissions import MethodPermission

FLAG = flag_required("label_management")
POLL_SECONDS = 5


def _bad(exc: Exception, code: int = status.HTTP_400_BAD_REQUEST) -> Response:
    return Response({"detail": str(exc)}, status=code)


class _Staff(APIView):
    """Reads need ``read_permission``; everything else needs ``write_permission``."""

    permission_classes = [FLAG, RBACPermission]
    read_permission = "manage_labels"
    write_permission = "manage_labels"
    required_permission = MethodPermission()


class AgentListCreateView(_Staff):
    @extend_schema(responses=AgentSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(AgentSerializer(PrintAgent.objects.all(), many=True).data)

    @extend_schema(request=AgentCreateSerializer, responses={201: AgentCreatedSerializer})
    def post(self, request: Request) -> Response:
        ser = AgentCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        agent, code = services.create_agent(name=ser.validated_data["name"], actor=request.user)
        body = {
            "agent": AgentSerializer(agent).data,
            "enrolment_code": code,
            "expires_in_minutes": services.ENROLMENT_MINUTES,
        }
        return Response(body, status=status.HTTP_201_CREATED)


class AgentRevokeView(_Staff):
    @extend_schema(request=None, responses=AgentSerializer)
    def post(self, request: Request, pk: int) -> Response:
        agent = get_object_or_404(PrintAgent, pk=pk)
        return Response(
            AgentSerializer(services.revoke_agent(agent=agent, actor=request.user)).data
        )


class SigningKeyView(_Staff):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        try:
            return Response({"public_key": security.server_public_key()})
        except security.SigningNotConfiguredError as exc:
            return _bad(exc, status.HTTP_409_CONFLICT)


class LabelPrinterListCreateView(_Staff):
    read_permission = "print_labels"

    @extend_schema(responses=LabelPrinterSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(LabelPrinterSerializer(LabelPrinter.objects.all(), many=True).data)

    @extend_schema(request=LabelPrinterSerializer, responses={201: LabelPrinterSerializer})
    def post(self, request: Request) -> Response:
        ser = LabelPrinterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        try:
            printer = services.create_printer(
                code=request.data.get("code", ""),
                name=data["name"],
                windows_queue=data["windows_queue"],
                dpi=data["dpi"],
                media_width_mm=data["media_width_mm"],
                agent=data.get("agent"),
                actor=request.user,
            )
        except services.PrintQueueError as exc:
            return _bad(exc)
        return Response(LabelPrinterSerializer(printer).data, status=status.HTTP_201_CREATED)


class LabelPrinterDetailView(_Staff):
    @extend_schema(request=LabelPrinterUpdateSerializer, responses=LabelPrinterSerializer)
    def patch(self, request: Request, pk: int) -> Response:
        printer = get_object_or_404(LabelPrinter, pk=pk)
        ser = LabelPrinterUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        changes = dict(ser.validated_data)
        if "agent_id" in changes:
            changes["agent"] = changes.pop("agent_id")
        try:
            printer = services.update_printer(printer=printer, changes=changes, actor=request.user)
        except services.PrintQueueError as exc:
            return _bad(exc)
        return Response(LabelPrinterSerializer(printer).data)


class TaskListCreateView(_Staff):
    read_permission = "print_labels"
    write_permission = "print_labels"

    @extend_schema(responses=TaskSerializer(many=True))
    def get(self, request: Request) -> Response:
        tasks = list(PrintTask.objects.select_related("printer")[:50])
        jobs = label_services.job_summaries([t.label_job_id for t in tasks])
        return Response(TaskSerializer(tasks, many=True, context={"jobs": jobs}).data)

    @extend_schema(request=TaskCreateSerializer, responses={201: TaskSerializer})
    def post(self, request: Request) -> Response:
        ser = TaskCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            task = services.queue_task(
                label_job_id=ser.validated_data["label_job_id"],
                printer=ser.validated_data["printer_id"],
                reason=ser.validated_data["reason"],
                actor=request.user,
            )
        except services.PrintQueueError as exc:
            return _bad(exc)
        jobs = label_services.job_summaries([task.label_job_id])
        return Response(
            TaskSerializer(task, context={"jobs": jobs}).data, status=status.HTTP_201_CREATED
        )


class TaskCancelView(_Staff):
    read_permission = "print_labels"
    write_permission = "print_labels"

    @extend_schema(request=None, responses=TaskSerializer)
    def post(self, request: Request, pk: int) -> Response:
        task = get_object_or_404(PrintTask, pk=pk)
        try:
            task = services.cancel_task(task=task, actor=request.user)
        except services.PrintQueueError as exc:
            return _bad(exc, status.HTTP_409_CONFLICT)
        return Response(TaskSerializer(task).data)


# ---------------------------------------------------------------- agent routes (no session)


class AgentEnrolView(APIView):
    """Public by design: the one-time code is the credential. Limited by address."""

    authentication_classes: list[Any] = []
    permission_classes = [FLAG, AllowAny]

    @extend_schema(request=EnrolSerializer, responses={201: EnrolledSerializer})
    def post(self, request: Request) -> Response:
        if is_rate_limited("agent_enrol", get_client_ip(request), 10, 3600):
            return Response(
                {"detail": "Too many attempts. Try again later."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        ser = EnrolSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            key = security.server_public_key()
            agent = services.enrol_agent(
                code=ser.validated_data["code"],
                public_key=ser.validated_data["public_key"],
                version=ser.validated_data["version"],
            )
        except security.SigningNotConfiguredError as exc:
            return _bad(exc, status.HTTP_409_CONFLICT)
        except services.PrintQueueError as exc:
            return _bad(exc)
        body = {"agent_id": agent.pk, "server_public_key": key, "poll_seconds": POLL_SECONDS}
        return Response(body, status=status.HTTP_201_CREATED)


class _Agent(APIView):
    authentication_classes: list[Any] = []
    permission_classes = [FLAG, security.IsSignedAgent]


class AgentWhoAmIView(_Agent):
    """Checks the agent's signature and clock without taking any work from the queue."""

    @extend_schema(responses=AgentWhoAmISerializer)
    def get(self, request: Request) -> Response:
        agent: PrintAgent = request.agent  # type: ignore[attr-defined]
        printers = [
            {
                "code": p.code,
                "windows_queue": p.windows_queue,
                "dpi": p.dpi,
                "is_active": p.is_active,
            }
            for p in LabelPrinter.objects.filter(agent=agent)
        ]
        return Response(
            {
                "agent_id": agent.pk,
                "name": agent.name,
                "printers": printers,
                "server_time": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )


class AgentPollView(_Agent):
    @extend_schema(responses=AgentTaskSerializer(many=True))
    def get(self, request: Request) -> Response:
        tasks = services.poll_tasks(agent=request.agent)  # type: ignore[attr-defined]
        body = [
            {
                "task_id": t.pk,
                "printer_code": t.printer.code,
                "windows_queue": t.printer.windows_queue,
                "dpi": t.dpi,
                "expires_at": t.expires_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "zpl": t.zpl,
                "zpl_sha256": t.zpl_sha256,
                "signature": t.signature,
            }
            for t in tasks
        ]
        return Response(body)


class AgentResultView(_Agent):
    @extend_schema(request=AgentResultSerializer, responses=TaskSerializer)
    def post(self, request: Request, pk: int) -> Response:
        ser = AgentResultSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            task = services.report_result(
                agent=request.agent,  # type: ignore[attr-defined]
                task_id=pk,
                outcome=ser.validated_data["outcome"],
                error=ser.validated_data["error"],
            )
        except services.PrintQueueError as exc:
            return _bad(exc, status.HTTP_409_CONFLICT)
        return Response(TaskSerializer(task).data)
