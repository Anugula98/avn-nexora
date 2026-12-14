from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from manufacturing.models import Printer, PrintJob, Spool
from manufacturing.serializers import (
    AssignPrintJobSerializer,
    CompletePrintJobSerializer,
    FailPrintJobSerializer,
    InspectPrintJobSerializer,
    MaintenanceLogSerializer,
    PackPrintJobSerializer,
    PrinterSerializer,
    PrintJobSerializer,
    SpoolSerializer,
    StartPrintJobSerializer,
)
from manufacturing.services import (
    assign_print_job,
    complete_print_job,
    compute_order_margin_report,
    create_print_job_for_personalised_order,
    create_printer,
    create_spool,
    fail_print_job,
    get_customer_order_manufacturing_status,
    get_manufacturing_dashboard_metrics,
    get_operator_console_jobs,
    handoff_order_to_shipping,
    inspect_print_job,
    log_printer_maintenance,
    pack_print_job,
    pause_print_job,
    reprint_failed_job,
    start_print_job,
    update_printer,
)
from orders.models import Order


class PrinterListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(responses=PrinterSerializer(many=True))
    def get(self, request: Request) -> Response:
        printers = Printer.objects.prefetch_related("maintenance_logs").all()
        return Response(PrinterSerializer(printers, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(request=PrinterSerializer, responses={201: PrinterSerializer})
    def post(self, request: Request) -> Response:
        serializer = PrinterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        printer = create_printer(actor=request.user, data=serializer.validated_data)
        return Response(PrinterSerializer(printer).data, status=status.HTTP_201_CREATED)


class PrinterDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(responses=PrinterSerializer)
    def get(self, request: Request, printer_id: str) -> Response:
        printer = get_object_or_404(
            Printer.objects.prefetch_related("maintenance_logs"), id=printer_id
        )
        return Response(PrinterSerializer(printer).data, status=status.HTTP_200_OK)

    @extend_schema(request=PrinterSerializer, responses=PrinterSerializer)
    def patch(self, request: Request, printer_id: str) -> Response:
        printer = get_object_or_404(Printer, id=printer_id)
        serializer = PrinterSerializer(printer, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_printer(
            printer=printer, actor=request.user, data=serializer.validated_data
        )
        return Response(PrinterSerializer(updated).data, status=status.HTTP_200_OK)


class PrinterMaintenanceLogView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=MaintenanceLogSerializer, responses={201: MaintenanceLogSerializer})
    def post(self, request: Request, printer_id: str) -> Response:
        printer = get_object_or_404(Printer, id=printer_id)
        serializer = MaintenanceLogSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        log = log_printer_maintenance(
            printer=printer,
            actor=request.user,
            maintenance_type=serializer.validated_data["maintenance_type"],
            notes=serializer.validated_data.get("notes", ""),
            next_due_at=serializer.validated_data.get("next_due_at"),
        )
        return Response(MaintenanceLogSerializer(log).data, status=status.HTTP_201_CREATED)


class SpoolListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(responses=SpoolSerializer(many=True))
    def get(self, request: Request) -> Response:
        spools = Spool.objects.all()
        return Response(SpoolSerializer(spools, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(request=SpoolSerializer, responses={201: SpoolSerializer})
    def post(self, request: Request) -> Response:
        serializer = SpoolSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            spool = create_spool(actor=request.user, data=serializer.validated_data)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SpoolSerializer(spool).data, status=status.HTTP_201_CREATED)


class PrintJobQueueView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(responses=PrintJobSerializer(many=True))
    def get(self, request: Request) -> Response:
        jobs = get_operator_console_jobs()
        return Response(PrintJobSerializer(jobs, many=True).data, status=status.HTTP_200_OK)


class PrintJobAssignView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=AssignPrintJobSerializer, responses=PrintJobSerializer)
    def post(self, request: Request, job_id: str) -> Response:
        job = get_object_or_404(PrintJob, id=job_id)
        serializer = AssignPrintJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        printer = get_object_or_404(Printer, id=serializer.validated_data["printer_id"])
        try:
            updated = assign_print_job(
                job=job,
                printer=printer,
                operator_id=serializer.validated_data.get("operator_id"),
                priority=serializer.validated_data.get("priority"),
                due_at=serializer.validated_data.get("due_at"),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PrintJobSerializer(updated).data, status=status.HTTP_200_OK)


class PrintJobFromPersonalisedView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: PrintJobSerializer})
    def post(self, request: Request, order_id: str) -> Response:
        try:
            job = create_print_job_for_personalised_order(
                personalised_order_id=order_id,
                material_code=str(request.data.get("material_code", "pla")),
                color_name=str(request.data.get("color_name", "Standard")),
                priority=int(request.data.get("priority", 3)),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PrintJobSerializer(job).data, status=status.HTTP_201_CREATED)


class PrintJobStartView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=StartPrintJobSerializer, responses=PrintJobSerializer)
    def post(self, request: Request, job_id: str) -> Response:
        job = get_object_or_404(PrintJob, id=job_id)
        serializer = StartPrintJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        spool = None
        if serializer.validated_data.get("spool_id"):
            spool = get_object_or_404(Spool, id=serializer.validated_data["spool_id"])
        try:
            updated = start_print_job(
                job=job,
                spool=spool,
                started_at=serializer.validated_data.get("started_at"),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PrintJobSerializer(updated).data, status=status.HTTP_200_OK)


class PrintJobPauseView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=PrintJobSerializer)
    def post(self, request: Request, job_id: str) -> Response:
        job = get_object_or_404(PrintJob, id=job_id)
        try:
            updated = pause_print_job(
                job=job,
                notes=str(request.data.get("notes", "")),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PrintJobSerializer(updated).data, status=status.HTTP_200_OK)


class PrintJobCompleteView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=CompletePrintJobSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request, job_id: str) -> Response:
        job = get_object_or_404(PrintJob, id=job_id)
        serializer = CompletePrintJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        spool = None
        if serializer.validated_data.get("spool_id"):
            spool = get_object_or_404(Spool, id=serializer.validated_data["spool_id"])
        try:
            updated, low_spool_alert = complete_print_job(
                job=job,
                actual_grams=serializer.validated_data["actual_grams"],
                actual_time_hours=serializer.validated_data["actual_time_hours"],
                completed_at=serializer.validated_data.get("completed_at"),
                spool=spool,
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        data = dict(PrintJobSerializer(updated).data)
        data["low_spool_alert"] = low_spool_alert
        return Response(data, status=status.HTTP_200_OK)


class PrintJobFailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=FailPrintJobSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request, job_id: str) -> Response:
        job = get_object_or_404(PrintJob, id=job_id)
        serializer = FailPrintJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        spool = None
        if serializer.validated_data.get("spool_id"):
            spool = get_object_or_404(Spool, id=serializer.validated_data["spool_id"])
        photo = request.FILES.get("photo")
        try:
            updated, low_spool_alert = fail_print_job(
                job=job,
                failure_reason=serializer.validated_data["failure_reason"],
                wasted_grams=serializer.validated_data["wasted_grams"],
                failure_photo_name=photo.name if photo else "",
                failure_photo_bytes=photo.read() if photo else None,
                spool=spool,
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        data = dict(PrintJobSerializer(updated).data)
        data["low_spool_alert"] = low_spool_alert
        return Response(data, status=status.HTTP_200_OK)


class PrintJobReprintView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: PrintJobSerializer})
    def post(self, request: Request, job_id: str) -> Response:
        job = get_object_or_404(PrintJob, id=job_id)
        try:
            reprint = reprint_failed_job(job=job, actor=request.user)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PrintJobSerializer(reprint).data, status=status.HTTP_201_CREATED)


class PrintJobInspectView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=InspectPrintJobSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request, job_id: str) -> Response:
        job = get_object_or_404(PrintJob, id=job_id)
        serializer = InspectPrintJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        photo = request.FILES.get("photo")
        try:
            inspection, rework_job = inspect_print_job(
                job=job,
                passed=serializer.validated_data["passed"],
                checklist_results=serializer.validated_data["checklist_results"],
                notes=serializer.validated_data["notes"],
                photo_name=photo.name if photo else "",
                photo_bytes=photo.read() if photo else None,
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        job.refresh_from_db()
        return Response(
            {
                "job": PrintJobSerializer(job).data,
                "inspection_passed": inspection.passed,
                "rework_job_id": str(rework_job.id) if rework_job else None,
            },
            status=status.HTTP_200_OK,
        )


class PrintJobPackView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=PackPrintJobSerializer, responses=PrintJobSerializer)
    def post(self, request: Request, job_id: str) -> Response:
        job = get_object_or_404(PrintJob, id=job_id)
        serializer = PackPrintJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            pack_print_job(
                job=job,
                checklist_results=serializer.validated_data["checklist_results"],
                package_weight_grams=serializer.validated_data["package_weight_grams"],
                dimensions_cm=serializer.validated_data["dimensions_cm"],
                notes=serializer.validated_data["notes"],
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        job.refresh_from_db()
        return Response(PrintJobSerializer(job).data, status=status.HTTP_200_OK)


class OrderHandoffShippingView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request, order_id: int) -> Response:
        get_object_or_404(Order, pk=order_id)
        try:
            res = handoff_order_to_shipping(
                order_id=order_id,
                warehouse_id=int(request.data.get("warehouse_id", 1)),
                weight_grams=int(request.data.get("weight_grams", 500)),
                dimensions_cm=str(request.data.get("dimensions_cm", "20x20x20")),
                courier=str(request.data.get("courier", "")),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(res, status=status.HTTP_201_CREATED)


class OrderMarginReportView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, order_id: int) -> Response:
        return Response(compute_order_margin_report(order_id), status=status.HTTP_200_OK)


class ManufacturingDashboardView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_manufacturing"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(get_manufacturing_dashboard_metrics(), status=status.HTTP_200_OK)


class CustomerOrderManufacturingStatusView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, order_id: int) -> Response:
        get_object_or_404(Order, pk=order_id)
        try:
            payload = get_customer_order_manufacturing_status(order_id=order_id, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(payload, status=status.HTTP_200_OK)
