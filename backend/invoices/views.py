from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission, has_permission
from common.private_files import private_file_response
from invoices import services
from invoices.models import Invoice
from invoices.serializers import (
    CustomerInvoiceSerializer,
    GSTSummarySerializer,
    InvoiceDownloadLinkSerializer,
)


class CustomerInvoiceListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=CustomerInvoiceSerializer(many=True))
    def get(self, request: Request) -> Response:
        services.ensure_invoices_for_user(request.user.pk)
        invoices = (
            Invoice.objects.filter(user_id=request.user.pk)
            .select_related("order", "seller")
            .order_by("-pk")
        )
        return Response(
            CustomerInvoiceSerializer(invoices, many=True).data,
            headers={"Cache-Control": "private, no-store"},
        )


class InvoiceDownloadLinkView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=InvoiceDownloadLinkSerializer)
    def get(self, request: Request, invoice_id: int) -> Response:
        invoice = get_object_or_404(Invoice, pk=invoice_id)
        is_finance = has_permission(request.user, "accounts.manage_finance")
        if not is_finance and invoice.user_id != request.user.pk:
            return Response(
                {"detail": "You do not have permission to download this invoice."},
                status=status.HTTP_403_FORBIDDEN,
            )
        token = services.generate_download_token(invoice.pk, request.user.pk)
        return Response({"download_url": f"/api/v1/invoices/download/?token={token}"})


class InvoiceDownloadFileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.BINARY)
    def get(self, request: Request) -> FileResponse | Response:
        token = str(request.query_params.get("token", "")).strip()
        try:
            payload = services.verify_download_token(token)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_403_FORBIDDEN)

        invoice = get_object_or_404(Invoice, pk=payload.get("invoice_id"))
        is_finance = has_permission(request.user, "accounts.manage_finance")
        if not is_finance and invoice.user_id != request.user.pk:
            return Response({"detail": "Access denied."}, status=status.HTTP_403_FORBIDDEN)

        try:
            content = services.read_invoice_pdf(invoice)
        except FileNotFoundError:
            return Response({"detail": "PDF file missing."}, status=status.HTTP_404_NOT_FOUND)
        except OSError:
            return Response(
                {"detail": "Invoice storage is temporarily unavailable. Please retry."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return private_file_response(
            content, name=f"{invoice.invoice_number.replace('/', '_')}.pdf",
            content_type="application/pdf",
        )


class AdminGSTSummaryView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_finance"

    @extend_schema(responses=GSTSummarySerializer)
    def get(self, request: Request) -> Response:
        fy = request.query_params.get("financial_year")
        return Response(services.get_gst_summary(financial_year=fy))


class AdminInvoiceRegisterCSVView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_finance"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> HttpResponse:
        csv_text = services.export_invoice_register_csv()
        res = HttpResponse(csv_text, content_type="text/csv")
        res["Content-Disposition"] = 'attachment; filename="avn_invoice_register.csv"'
        return res
