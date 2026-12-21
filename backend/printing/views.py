from __future__ import annotations

import io
import os

from django.conf import settings
from django.db import transaction
from django.http import FileResponse, HttpResponse
from django.http.response import HttpResponseBase
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from audit.services import record_audit_event
from printing.models import (
    ModelFile,
    PersonalisedAsset,
    PersonalisedOrder,
    PersonalisedProductType,
    PrintColor,
    PrintDeliveryOption,
    PrinterProfile,
    PrintFinishOption,
    PrintInfillOption,
    PrintLayerHeight,
    PrintMaterial,
)
from printing.serializers import (
    ConfigureModelInputSerializer,
    CreatePersonalisedOrderSerializer,
    InitUploadSerializer,
    ModelConfigurationSerializer,
    ModelFileSerializer,
    PersonalisedAssetSerializer,
    PersonalisedOrderSerializer,
    PersonalisedProductTypeSerializer,
    PrintColorSerializer,
    PrintDeliveryOptionSerializer,
    PrinterProfileSerializer,
    PrintFinishOptionSerializer,
    PrintInfillOptionSerializer,
    PrintingStorageSettingsSerializer,
    PrintLayerHeightSerializer,
    PrintMaterialSerializer,
)
from printing.services import (
    MAX_PERSONALISED_IMAGE_BYTES,
    ModelFilePermissionError,
    ModelFileStateError,
    approve_personalised_design,
    assert_model_file_access,
    assert_personalised_order_access,
    claim_guest_model_files,
    complete_model_upload,
    configure_model_file,
    create_personalised_order,
    create_printer_profile,
    get_active_print_options,
    get_authorized_download_url,
    get_personalised_asset_download_url,
    get_storage_settings,
    init_model_upload,
    list_model_files,
    list_printer_profiles,
    request_personalised_revision,
    start_personalised_production,
    store_direct_upload,
    update_printer_profile,
    update_storage_settings,
    upload_personalised_asset,
    upload_staff_design_preview,
    verify_signed_download,
)
from printing.storage import SignedUrlError, read_local_object_bytes
from printing.validators import ModelFileValidationError


def _ensure_session_key(request: Request) -> str:
    if not request.session.session_key:
        request.session.create()
    return str(request.session.session_key or "")


def _current_session_key(request: Request) -> str:
    return str(request.session.session_key or "")


class InitModelUploadView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=InitUploadSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        serializer = InitUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session_key = _ensure_session_key(request)

        try:
            result = init_model_upload(
                user=request.user,
                session_key=session_key,
                original_name=serializer.validated_data["original_name"],
                size_bytes=serializer.validated_data["size_bytes"],
                declared_mime_type=serializer.validated_data.get("declared_mime_type", ""),
            )
        except ModelFileValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        model_file = result["model_file"]
        return Response(
            {
                "file": ModelFileSerializer(model_file).data,
                "upload_url": result["upload_url"],
                "upload_method": result["upload_method"],
                "expires_in": result["expires_in"],
            },
            status=status.HTTP_201_CREATED,
        )


class DirectModelUploadView(APIView):
    # The signed, expiring token in the URL is the only authorisation. The browser also sends its
    # session cookie, and session authentication would then demand a CSRF token the signed URL
    # cannot carry, so signed-in customers could not upload at all.
    authentication_classes: list[type] = []
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def put(self, request: Request, file_id: str) -> Response:
        model_file = get_object_or_404(ModelFile, id=file_id)
        token = str(request.query_params.get("token", ""))
        if not token:
            return Response(
                {"detail": "Signed upload token is required."}, status=status.HTTP_403_FORBIDDEN
            )

        try:
            # Not request.body: Django refuses that above 2.5 MB (DATA_UPLOAD_MAX_MEMORY_SIZE).
            # The limit for 3D files is checked while the body is read.
            body = request.stream or io.BytesIO()
            store_direct_upload(model_file=model_file, token=token, body=body)
        except SignedUrlError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except (ModelFileValidationError, ModelFileStateError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({"status": "received"}, status=status.HTTP_200_OK)


class CompleteModelUploadView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=ModelFileSerializer)
    def post(self, request: Request, file_id: str) -> Response:
        model_file = get_object_or_404(ModelFile, id=file_id)
        try:
            updated = complete_model_upload(
                model_file=model_file,
                user=request.user,
                session_key=_current_session_key(request),
            )
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except (ModelFileValidationError, ModelFileStateError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(ModelFileSerializer(updated).data, status=status.HTTP_200_OK)


class ModelFileListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=ModelFileSerializer(many=True))
    def get(self, request: Request) -> Response:
        files = list_model_files(user=request.user, session_key=_current_session_key(request))
        return Response(ModelFileSerializer(files, many=True).data, status=status.HTTP_200_OK)


class ModelFileDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=ModelFileSerializer)
    def get(self, request: Request, file_id: str) -> Response:
        model_file = get_object_or_404(ModelFile, id=file_id)
        try:
            assert_model_file_access(
                model_file,
                user=request.user,
                session_key=_current_session_key(request),
            )
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)

        return Response(ModelFileSerializer(model_file).data, status=status.HTTP_200_OK)


class ModelFileDownloadUrlView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, file_id: str) -> Response:
        model_file = get_object_or_404(ModelFile, id=file_id)
        try:
            payload = get_authorized_download_url(
                model_file=model_file,
                user=request.user,
                session_key=_current_session_key(request),
            )
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except ModelFileStateError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(payload, status=status.HTTP_200_OK)


class SignedModelDownloadView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, file_id: str) -> HttpResponse:
        model_file = get_object_or_404(ModelFile, id=file_id)
        token = str(request.query_params.get("token", ""))
        if not token:
            return Response(
                {"detail": "Signed download token is required."}, status=status.HTTP_403_FORBIDDEN
            )

        try:
            verify_signed_download(model_file=model_file, token=token)
            content = read_local_object_bytes(model_file.storage_key)
        except SignedUrlError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except FileNotFoundError:
            return Response(
                {"detail": "File not found in storage."}, status=status.HTTP_404_NOT_FOUND
            )

        safe_name = os.path.basename(model_file.original_name).replace('"', "")
        response = HttpResponse(
            content, content_type=model_file.declared_mime_type or "application/octet-stream"
        )
        response["Content-Disposition"] = f'attachment; filename="{safe_name}"'
        return response


class ClaimGuestUploadsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        claimed = claim_guest_model_files(
            session_key=_current_session_key(request),
            user_id=request.user.pk,
        )
        return Response({"claimed": claimed}, status=status.HTTP_200_OK)


class AdminPrintingStorageSettingsView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(responses=PrintingStorageSettingsSerializer)
    def get(self, request: Request) -> Response:
        settings_obj = get_storage_settings()
        return Response(
            PrintingStorageSettingsSerializer(settings_obj).data, status=status.HTTP_200_OK
        )

    @extend_schema(
        request=PrintingStorageSettingsSerializer,
        responses=PrintingStorageSettingsSerializer,
    )
    def patch(self, request: Request) -> Response:
        settings_obj = get_storage_settings()
        serializer = PrintingStorageSettingsSerializer(
            settings_obj, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        updated = update_storage_settings(actor=request.user, data=serializer.validated_data)
        return Response(PrintingStorageSettingsSerializer(updated).data, status=status.HTTP_200_OK)


class AdminPrinterProfileListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(responses=PrinterProfileSerializer(many=True))
    def get(self, request: Request) -> Response:
        printers = list_printer_profiles()
        return Response(
            PrinterProfileSerializer(printers, many=True).data, status=status.HTTP_200_OK
        )

    @extend_schema(request=PrinterProfileSerializer, responses={201: PrinterProfileSerializer})
    def post(self, request: Request) -> Response:
        serializer = PrinterProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        printer = create_printer_profile(actor=request.user, data=serializer.validated_data)
        return Response(PrinterProfileSerializer(printer).data, status=status.HTTP_201_CREATED)


class AdminPrinterProfileDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(request=PrinterProfileSerializer, responses=PrinterProfileSerializer)
    def patch(self, request: Request, printer_id: int) -> Response:
        printer = get_object_or_404(PrinterProfile, id=printer_id)
        serializer = PrinterProfileSerializer(printer, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_printer_profile(
            printer=printer,
            actor=request.user,
            data=serializer.validated_data,
        )
        return Response(PrinterProfileSerializer(updated).data, status=status.HTTP_200_OK)


class PrintOptionsView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        opts = get_active_print_options()
        return Response(
            {
                "materials": PrintMaterialSerializer(opts["materials"], many=True).data,
                "colors": PrintColorSerializer(opts["colors"], many=True).data,
                "layer_heights": PrintLayerHeightSerializer(opts["layer_heights"], many=True).data,
                "infill_options": PrintInfillOptionSerializer(
                    opts["infill_options"], many=True
                ).data,
                "finish_options": PrintFinishOptionSerializer(
                    opts["finish_options"], many=True
                ).data,
                "delivery_options": PrintDeliveryOptionSerializer(
                    opts["delivery_options"], many=True
                ).data,
                "printers": PrinterProfileSerializer(opts["printers"], many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class ConfigureModelFileView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        request=ConfigureModelInputSerializer,
        responses={201: ModelConfigurationSerializer},
    )
    def post(self, request: Request, file_id: str) -> Response:
        model_file = get_object_or_404(ModelFile, id=file_id)
        serializer = ConfigureModelInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            config = configure_model_file(
                model_file=model_file,
                user=request.user,
                session_key=_current_session_key(request),
                data=serializer.validated_data,
            )
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except (ModelFileValidationError, ModelFileStateError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(ModelConfigurationSerializer(config).data, status=status.HTTP_201_CREATED)


ADMIN_OPTION_MAP: dict[str, tuple[type, type]] = {
    "materials": (PrintMaterial, PrintMaterialSerializer),
    "colors": (PrintColor, PrintColorSerializer),
    "layer-heights": (PrintLayerHeight, PrintLayerHeightSerializer),
    "infill": (PrintInfillOption, PrintInfillOptionSerializer),
    "finishes": (PrintFinishOption, PrintFinishOptionSerializer),
    "delivery": (PrintDeliveryOption, PrintDeliveryOptionSerializer),
}


class AdminPrintOptionView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    @transaction.atomic
    def post(self, request: Request, option_kind: str) -> Response:
        entry = ADMIN_OPTION_MAP.get(option_kind)
        if not entry:
            return Response({"detail": "Unknown option type."}, status=status.HTTP_404_NOT_FOUND)
        _, serializer_cls = entry
        serializer = serializer_cls(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        record_audit_event(
            action="create",
            model_name=f"printing.{obj.__class__.__name__}",
            object_id=str(obj.pk),
            actor=request.user,
            new_values={"id": obj.pk},
        )
        return Response(serializer_cls(obj).data, status=status.HTTP_201_CREATED)


def _personalised_offered() -> None:
    """New personalised requests wait for a price and payment (PROD-099, owner 2026-12-21).

    Requests already made go on as before; staff finish them.
    """
    if not settings.PERSONALISED_PRODUCTS_ENABLED:
        raise NotFound("Personalised products are not offered yet. Ask for a quote instead.")


class PersonalisedProductTypeListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=PersonalisedProductTypeSerializer(many=True))
    def get(self, request: Request) -> Response:
        _personalised_offered()
        types = PersonalisedProductType.objects.filter(is_active=True).order_by(
            "sort_order", "name"
        )
        return Response(
            PersonalisedProductTypeSerializer(types, many=True).data, status=status.HTTP_200_OK
        )


class PersonalisedOrderListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=PersonalisedOrderSerializer(many=True))
    def get(self, request: Request) -> Response:
        orders = PersonalisedOrder.objects.filter(customer_id=request.user.pk).prefetch_related(
            "assets", "revisions"
        )
        return Response(
            PersonalisedOrderSerializer(orders, many=True).data, status=status.HTTP_200_OK
        )

    @extend_schema(
        request=CreatePersonalisedOrderSerializer,
        responses={201: PersonalisedOrderSerializer},
    )
    def post(self, request: Request) -> Response:
        _personalised_offered()
        serializer = CreatePersonalisedOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order = create_personalised_order(user=request.user, **serializer.validated_data)
        except ModelFileValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PersonalisedOrderSerializer(order).data, status=status.HTTP_201_CREATED)


class PersonalisedOrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=PersonalisedOrderSerializer)
    def get(self, request: Request, order_id: str) -> Response:
        order = get_object_or_404(
            PersonalisedOrder.objects.prefetch_related("assets", "revisions"),
            id=order_id,
        )
        try:
            assert_personalised_order_access(order, user=request.user)
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(PersonalisedOrderSerializer(order).data, status=status.HTTP_200_OK)


class PersonalisedAssetUploadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: PersonalisedAssetSerializer})
    def post(self, request: Request, order_id: str) -> Response:
        order = get_object_or_404(PersonalisedOrder, id=order_id)
        uploaded = request.FILES.get("file")
        if uploaded is None:
            return Response({"detail": "File is required."}, status=status.HTTP_400_BAD_REQUEST)
        if uploaded.size > MAX_PERSONALISED_IMAGE_BYTES:
            return Response(
                {"detail": "Image must be at most 10 MB."}, status=status.HTTP_400_BAD_REQUEST
            )
        role = str(request.data.get("role", PersonalisedAsset.ROLE_CUSTOMER_PHOTO))
        if role not in (
            PersonalisedAsset.ROLE_CUSTOMER_PHOTO,
            PersonalisedAsset.ROLE_CUSTOMER_LOGO,
        ):
            return Response(
                {"detail": "Invalid customer asset role."}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            asset = upload_personalised_asset(
                order=order,
                user=request.user,
                role=role,
                original_name=uploaded.name,
                payload=uploaded.read(),
            )
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except ModelFileValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PersonalisedAssetSerializer(asset).data, status=status.HTTP_201_CREATED)


class PersonalisedAssetDownloadUrlView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, asset_id: str) -> Response:
        asset = get_object_or_404(
            PersonalisedAsset.objects.select_related("personalised_order"), id=asset_id
        )
        try:
            payload = get_personalised_asset_download_url(asset=asset, user=request.user)
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(
            payload, status=status.HTTP_200_OK, headers={"Cache-Control": "private, no-store"}
        )


class PersonalisedAssetDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.BINARY)
    def get(self, request: Request, asset_id: str) -> HttpResponseBase:
        asset = get_object_or_404(
            PersonalisedAsset.objects.select_related("personalised_order"), id=asset_id
        )
        try:
            assert_personalised_order_access(asset.personalised_order, user=request.user)
            content = read_local_object_bytes(asset.storage_key)
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except FileNotFoundError:
            return Response(
                {"detail": "File not found in storage."}, status=status.HTTP_404_NOT_FOUND
            )
        return FileResponse(
            io.BytesIO(content), as_attachment=True, filename=asset.original_name,
            content_type=asset.mime_type, headers={"Cache-Control": "private, no-store"},
        )


class PersonalisedApproveView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=PersonalisedOrderSerializer)
    def post(self, request: Request, order_id: str) -> Response:
        order = get_object_or_404(PersonalisedOrder, id=order_id)
        try:
            updated = approve_personalised_design(
                order=order,
                user=request.user,
                notes=str(request.data.get("notes", "")),
            )
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except ModelFileStateError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PersonalisedOrderSerializer(updated).data, status=status.HTTP_200_OK)


class PersonalisedRevisionView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=PersonalisedOrderSerializer)
    def post(self, request: Request, order_id: str) -> Response:
        order = get_object_or_404(PersonalisedOrder, id=order_id)
        notes = str(request.data.get("notes", "")).strip()
        if not notes:
            return Response(
                {"detail": "Revision notes are required."}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            updated = request_personalised_revision(order=order, user=request.user, notes=notes)
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except ModelFileStateError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PersonalisedOrderSerializer(updated).data, status=status.HTTP_200_OK)


class AdminPersonalisedPreviewUploadView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=PersonalisedOrderSerializer)
    def post(self, request: Request, order_id: str) -> Response:
        order = get_object_or_404(PersonalisedOrder, id=order_id)
        uploaded = request.FILES.get("file")
        if uploaded is None:
            return Response(
                {"detail": "Preview file is required."}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            updated = upload_staff_design_preview(
                order=order,
                staff_user=request.user,
                original_name=uploaded.name,
                payload=uploaded.read(),
                notes=str(request.data.get("notes", "")),
            )
        except ModelFileValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PersonalisedOrderSerializer(updated).data, status=status.HTTP_200_OK)


class AdminPersonalisedStartProductionView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=PersonalisedOrderSerializer)
    def post(self, request: Request, order_id: str) -> Response:
        order = get_object_or_404(PersonalisedOrder, id=order_id)
        try:
            updated = start_personalised_production(order=order, staff_user=request.user)
        except ModelFileStateError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PersonalisedOrderSerializer(updated).data, status=status.HTTP_200_OK)
