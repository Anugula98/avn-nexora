from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http.response import HttpResponseBase
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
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
from orders.models import Order
from printing.storage import read_object_bytes
from returns import services
from returns.models import ReturnPhoto, ReturnRequest


class ReturnLineInput(serializers.Serializer):
    variant_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=10000)
    line_id = serializers.IntegerField(
        min_value=1, required=False,
        help_text="The order line, when an order has the product several times.",
    )


class ReturnRequestInput(serializers.Serializer):
    order_id = serializers.IntegerField(min_value=1)
    items = ReturnLineInput(  # type: ignore[call-arg]
        many=True, allow_empty=False, max_length=50
    )
    reason = serializers.CharField(max_length=255)
    photo_urls = serializers.ListField(
        child=serializers.CharField(max_length=500), max_length=5, required=False,
        help_text="No longer accepted. Upload photos to /returns/{id}/photos/ instead.",
    )

    def validate_photo_urls(self, value: list[str]) -> list[str]:
        if value:
            raise serializers.ValidationError(
                "Links to photos are not accepted. Upload the photos to the return instead."
            )
        return value


class CustomerReturnSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    order_id = serializers.IntegerField()
    order_number = serializers.CharField()
    created_at = serializers.DateTimeField()
    status = serializers.CharField()
    return_awb = serializers.CharField(allow_blank=True)
    refund_amount_inr = serializers.DecimalField(max_digits=12, decimal_places=2)


class CreatedReturnSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.CharField()
    order_id = serializers.IntegerField()


class ReturnPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReturnPhoto
        fields = ["id", "file_name", "content_type", "size_bytes", "created_at"]
        read_only_fields = fields


PHOTO_DOWNLOAD = "returns-photo-download"


def _visible_photo(request: Request, photo_id: int) -> ReturnPhoto:
    photo = get_object_or_404(ReturnPhoto.objects.select_related("return_request"), pk=photo_id)
    staff = has_permission(request.user, "accounts.manage_order") or has_permission(
        request.user, "accounts.manage_finance"
    )
    if not staff and photo.return_request.user_id != request.user.pk:
        raise PermissionDenied("You do not have permission to see this photo.")
    return photo


class ReturnPhotoUploadView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    @extend_schema(
        request={
            "multipart/form-data": {
                "type": "object",
                "properties": {"file": {"type": "string", "format": "binary"}},
                "required": ["file"],
            }
        },
        responses={201: ReturnPhotoSerializer},
    )
    def post(self, request: Request, return_id: int) -> Response:
        req = get_object_or_404(ReturnRequest, pk=return_id, user_id=request.user.pk)
        upload = request.FILES.get("file")
        if upload is None:
            return Response({"detail": "file is required."}, status=status.HTTP_400_BAD_REQUEST)
        if (upload.size or 0) > services.MAX_RETURN_PHOTO_BYTES:
            return Response(
                {"detail": "A photo must not be larger than 10 MB."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            photo = services.add_return_photo(
                return_id=req.pk, file_name=upload.name or "", payload=upload.read()
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ReturnPhotoSerializer(photo).data, status=status.HTTP_201_CREATED)


class ReturnPhotoLinkView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=PrivateFileLinkSerializer)
    def get(self, request: Request, photo_id: int) -> Response:
        return Response(private_file_link(PHOTO_DOWNLOAD, _visible_photo(request, photo_id).pk))


class ReturnPhotoDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("token", str, required=True)], responses=OpenApiTypes.BINARY
    )
    def get(self, request: Request, photo_id: int) -> HttpResponseBase:
        check_private_file_token(
            str(request.query_params.get("token", "")), PHOTO_DOWNLOAD, photo_id
        )
        photo = _visible_photo(request, photo_id)
        try:
            content = read_object_bytes(photo.storage_key)
        except FileNotFoundError as exc:
            raise NotFound("The photo is no longer available.") from exc
        return private_file_response(
            content, name=photo.file_name, content_type=photo.content_type
        )


class ReturnRequestCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=CustomerReturnSerializer(many=True))
    def get(self, request: Request) -> Response:
        rows = ReturnRequest.objects.filter(user_id=request.user.pk).select_related("order")
        return Response(
            [
                {
                    "id": r.pk,
                    "order_id": r.order_id,
                    "order_number": r.order.order_number,
                    "created_at": r.created_at,
                    "status": r.status,
                    "return_awb": r.return_awb,
                    "refund_amount_inr": str(r.refund_amount_inr),
                }
                for r in rows
            ]
        )

    @extend_schema(request=ReturnRequestInput, responses={201: CreatedReturnSerializer})
    @transaction.atomic
    def post(self, request: Request) -> Response:
        serializer = ReturnRequestInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        data.pop("photo_urls", None)
        order = (
            Order.objects.select_for_update()
            .filter(pk=data["order_id"], user_id=request.user.pk)
            .first()
        )
        if order is None:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
        quantities: dict[int | None, int] = {}
        on_line = {line.pk: line for line in order.lines.all()}
        for line in on_line.values():
            quantities[line.variant_id] = quantities.get(line.variant_id, 0) + line.quantity
        of_line: dict[int, int] = {}
        for item in data["items"]:
            if line_id := item.get("line_id"):
                chosen = on_line.get(line_id)
                of_line[line_id] = of_line.get(line_id, 0) + item["quantity"]
                if chosen is None or chosen.variant_id != item["variant_id"]:
                    return Response(
                        {"detail": "This product is not part of the order."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if of_line[line_id] > chosen.quantity:
                    return Response(
                        {"detail": "A return quantity exceeds the quantity purchased."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            variant_id = item["variant_id"]
            remaining = quantities.get(variant_id, 0) - item["quantity"]
            if remaining < 0:
                return Response(
                    {"detail": "A return quantity exceeds the quantity purchased."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            quantities[variant_id] = remaining
        if ReturnRequest.objects.filter(
            order_id=order.pk, status=ReturnRequest.STATUS_REQUESTED
        ).exists():
            return Response(
                {"detail": "This order already has a pending return."},
                status=status.HTTP_409_CONFLICT,
            )
        try:
            req = services.create_return_request(**data)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {"id": req.pk, "status": req.status, "order_id": req.order_id},
            status=status.HTTP_201_CREATED,
        )


class AdminReturnApproveView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request, return_id: int) -> Response:
        get_object_or_404(ReturnRequest, pk=return_id)
        try:
            req = services.approve_return_request(return_id=return_id, actor=request.user)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"id": req.pk, "status": req.status, "return_awb": req.return_awb})


class AdminReturnInspectView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_finance"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request, return_id: int) -> Response:
        decision = str(request.data.get("decision", "")).strip()
        try:
            amount = Decimal(str(request.data.get("refund_amount_inr", "0.00")))
        except InvalidOperation:
            return Response(
                {"detail": "Invalid refund_amount_inr."}, status=status.HTTP_400_BAD_REQUEST
            )
        get_object_or_404(ReturnRequest, pk=return_id)
        try:
            req = services.inspect_and_decide_return(
                return_id=return_id,
                decision=decision,
                refund_amount_inr=amount,
                restock_approved=bool(request.data.get("restock_approved", False)),
                notes=str(request.data.get("notes", "")),
                actor=request.user,
                bank_reference=str(request.data.get("bank_reference", "")),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "id": req.pk,
                "status": req.status,
                "refund_amount_inr": str(req.refund_amount_inr),
                "restock_approved": req.restock_approved,
            }
        )


class WarrantyRegisterView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        try:
            order_id = int(request.data["order_id"])
            variant_id = int(request.data["variant_id"])
            serial = str(request.data["serial_number"])
        except (KeyError, TypeError, ValueError):
            return Response(
                {"detail": "order_id, variant_id, and serial_number are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order = get_object_or_404(Order, pk=order_id, user_id=request.user.pk)
        try:
            reg = services.register_customer_warranty(
                order=order,
                variant_id=variant_id,
                serial_number=serial,
                customer_email=getattr(request.user, "email", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "id": reg.pk,
                "serial_number": reg.serial_number,
                "expires_at": reg.expires_at.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )


class WarrantyClaimView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        serial = str(request.data.get("serial_number", "")).strip()
        issue = str(request.data.get("issue_description", "")).strip()
        if not serial or not issue:
            return Response(
                {"detail": "serial_number and issue_description are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            claim = services.file_warranty_claim(
                serial_number=serial, issue_description=issue, user_id=request.user.pk
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "id": claim.pk,
                "status": claim.status,
                "shipping_charge_inr": f"{claim.shipping_charge_inr:.2f}",
            },
            status=status.HTTP_201_CREATED,
        )
