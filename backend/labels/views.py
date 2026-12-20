"""Staff API for labels and barcodes. Hidden (404) until the ``label_management`` flag is on.

Designing and publishing need ``manage_labels``; making and printing jobs need ``print_labels``
(separate, as the spec asks). Every PDF that leaves the system is logged: first print, or reprint
with a reason.
"""

from __future__ import annotations

from typing import Any

from django.db.models import Exists, OuterRef
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from common.flags import flag_required
from labels import services
from labels.models import LabelJob, LabelTemplate, LabelTemplateVersion
from labels.permissions import MethodPermission
from labels.serializers import (
    BarcodeAssignSerializer,
    BarcodeSerializer,
    DraftSerializer,
    JobCreateSerializer,
    JobListSerializer,
    JobSerializer,
    LabelVariableSerializer,
    PreviewSerializer,
    PrintOptionsSerializer,
    ReprintSerializer,
    TemplateCreateSerializer,
    TemplateSerializer,
    TemplateVersionSerializer,
    VariantChoiceSerializer,
)

LABELS_FLAG = flag_required("label_management")


def _error(exc: services.LabelError) -> Response:
    return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


def _pdf(content: bytes, name: str, *, inline: bool, warnings: list[str]) -> HttpResponse:
    response = HttpResponse(content, content_type="application/pdf")
    disposition = "inline" if inline else "attachment"
    response["Content-Disposition"] = f'{disposition}; filename="{name}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    if warnings:
        response["X-Label-Warnings"] = str(len(warnings))
    return response


def _download(out: services.PrintOutput, base: str) -> HttpResponse:
    response = HttpResponse(out.content, content_type=out.content_type)
    response["Content-Disposition"] = f'attachment; filename="{base}.{out.extension}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    if out.warnings:
        response["X-Label-Warnings"] = str(len(out.warnings))
    return response


def _options(request: Request) -> dict[str, Any]:
    ser = PrintOptionsSerializer(data=request.query_params)
    ser.is_valid(raise_exception=True)
    return {"output": ser.validated_data["output"], "dpi": int(ser.validated_data["dpi"])}


class _DesignView(APIView):
    permission_classes = [LABELS_FLAG, RBACPermission]
    required_permission = "manage_labels"


class _PrintView(APIView):
    permission_classes = [LABELS_FLAG, RBACPermission]
    required_permission = "print_labels"


class TemplateListCreateView(APIView):
    """Anyone who may print can see the templates; only designers may create one."""

    permission_classes = [LABELS_FLAG, RBACPermission]
    read_permission = "print_labels"
    write_permission = "manage_labels"
    required_permission = MethodPermission()

    @extend_schema(responses=TemplateSerializer(many=True))
    def get(self, request: Request) -> Response:
        queryset = LabelTemplate.objects.filter(is_active=True).annotate(
            is_published=Exists(
                LabelTemplateVersion.objects.filter(
                    template=OuterRef("pk"), status=LabelTemplateVersion.STATUS_PUBLISHED
                )
            )
        )
        return Response(TemplateSerializer(queryset, many=True).data)

    @extend_schema(request=TemplateCreateSerializer, responses={201: TemplateSerializer})
    def post(self, request: Request) -> Response:
        ser = TemplateCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            template = services.create_template(actor=request.user, **ser.validated_data)
        except services.LabelError as exc:
            return _error(exc)
        return Response(TemplateSerializer(template).data, status=status.HTTP_201_CREATED)


class TemplateDetailView(_DesignView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, pk: int) -> Response:
        template = get_object_or_404(LabelTemplate, pk=pk)
        return Response(
            {
                **TemplateSerializer(template).data,
                "versions": TemplateVersionSerializer(template.versions.all(), many=True).data,
            }
        )


class TemplateDraftView(_DesignView):
    @extend_schema(request=DraftSerializer, responses=TemplateVersionSerializer)
    def put(self, request: Request, pk: int) -> Response:
        template = get_object_or_404(LabelTemplate, pk=pk)
        ser = DraftSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            draft = services.save_draft(template=template, actor=request.user, **ser.validated_data)
        except services.LabelError as exc:
            return _error(exc)
        return Response(TemplateVersionSerializer(draft).data)


class TemplatePublishView(_DesignView):
    @extend_schema(request=None, responses=TemplateVersionSerializer)
    def post(self, request: Request, pk: int) -> Response:
        template = get_object_or_404(LabelTemplate, pk=pk)
        try:
            version = services.publish_template(template=template, actor=request.user)
        except services.LabelError as exc:
            return _error(exc)
        return Response(TemplateVersionSerializer(version).data)


class TemplatePreviewView(_DesignView):
    @extend_schema(request=PreviewSerializer, responses={200: OpenApiTypes.BINARY})
    def post(self, request: Request, pk: int) -> Any:
        template = get_object_or_404(LabelTemplate, pk=pk)
        ser = PreviewSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        layout = ser.validated_data.get("layout")
        if layout is None:
            latest = template.versions.first()
            layout = latest.schema_json if latest else {}
        try:
            result = services.preview(
                layout=layout,
                width_mm=template.width_mm,
                height_mm=template.height_mm,
                sheet_config=template.sheet_config,
                sample=ser.validated_data.get("sample"),
            )
        except services.LabelError as exc:
            return _error(exc)
        return _pdf(
            result.pdf, f"preview-{template.code}.pdf", inline=True, warnings=result.warnings
        )


class JobCreateView(_PrintView):
    @extend_schema(responses=JobListSerializer(many=True))
    def get(self, request: Request) -> Response:
        jobs = LabelJob.objects.select_related("template_version__template").prefetch_related(
            "items"
        )[:50]
        return Response(JobListSerializer(jobs, many=True).data)

    @extend_schema(request=JobCreateSerializer, responses={201: JobSerializer})
    def post(self, request: Request) -> Response:
        ser = JobCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key", "").strip()[:120] or None
        try:
            job, created = services.create_job(
                template_code=ser.validated_data["template_code"],
                items=ser.validated_data["items"],
                declarations=ser.validated_data.get("declarations"),
                idempotency_key=key,
                actor=request.user,
            )
        except services.LabelError as exc:
            return _error(exc)
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(JobSerializer(job).data, status=code)


class JobDetailView(_PrintView):
    @extend_schema(responses=JobSerializer)
    def get(self, request: Request, pk: int) -> Response:
        return Response(JobSerializer(get_object_or_404(LabelJob, pk=pk)).data)


class JobPrintView(_PrintView):
    @extend_schema(
        request=None, parameters=[PrintOptionsSerializer], responses={200: OpenApiTypes.BINARY}
    )
    def post(self, request: Request, pk: int) -> Any:
        job = get_object_or_404(LabelJob, pk=pk)
        options = _options(request)
        try:
            result = services.print_job(job=job, actor=request.user, **options)
        except services.AlreadyPrintedError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        except services.LabelError as exc:
            return _error(exc)
        return _download(result, job.job_number)


class JobReprintView(_PrintView):
    @extend_schema(
        request=ReprintSerializer,
        parameters=[PrintOptionsSerializer],
        responses={200: OpenApiTypes.BINARY},
    )
    def post(self, request: Request, pk: int) -> Any:
        job = get_object_or_404(LabelJob, pk=pk)
        ser = ReprintSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        options = _options(request)
        try:
            result = services.reprint_job(
                job=job, reason=ser.validated_data["reason"], actor=request.user, **options
            )
        except services.LabelError as exc:
            return _error(exc)
        return _download(result, f"{job.job_number}-reprint")


class LabelVariableListView(_PrintView):
    """The names a layout may use, their labels and sample values (read-only)."""

    @extend_schema(responses=LabelVariableSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(LabelVariableSerializer(services.label_variables(), many=True).data)


class VariantSearchView(_PrintView):
    """Variants to pick for a job or a barcode, by SKU, name or id. At most 20, none for ""."""

    @extend_schema(
        parameters=[OpenApiParameter("q", str, description="SKU, product or variant name, or id")],
        responses=VariantChoiceSerializer(many=True),
    )
    def get(self, request: Request) -> Response:
        rows = services.search_variants(str(request.query_params.get("q", "")))
        return Response(VariantChoiceSerializer(rows, many=True).data)


class BarcodeLookupView(_PrintView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        found = services.lookup_barcode(str(request.query_params.get("value", "")))
        if found is None:
            return Response({"detail": "No product has that barcode."}, status=404)
        return Response(found)


class BarcodeAssignView(_DesignView):
    @extend_schema(request=BarcodeAssignSerializer, responses={201: BarcodeSerializer})
    def post(self, request: Request) -> Response:
        ser = BarcodeAssignSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            code = services.assign_barcode(actor=request.user, **ser.validated_data)
        except services.LabelError as exc:
            return _error(exc)
        return Response(BarcodeSerializer(code).data, status=status.HTTP_201_CREATED)
