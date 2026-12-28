from __future__ import annotations

from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from accounts.services import remember_delivery_address
from common.ordering import refuse_while_paused
from printing.services import ModelFilePermissionError, ModelFileStateError
from quotations.models import QuoteRequest
from quotations.serializers import (
    QuoteAddressSerializer,
    QuoteCheckoutSerializer,
    QuoteRequestSerializer,
    RequestRevisionSerializer,
    SendManualQuoteSerializer,
    SubmitQuoteSerializer,
)
from quotations.services import (
    QuotePermissionError,
    QuoteTransitionError,
    accept_quote,
    assert_quote_access,
    checkout_accepted_quote,
    reject_quote,
    request_quote_revision,
    send_manual_quote,
    start_quote_review,
    submit_quote_request,
)


class CustomerQuoteListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=QuoteRequestSerializer(many=True))
    def get(self, request: Request) -> Response:
        quotes = QuoteRequest.objects.filter(customer_id=request.user.pk).prefetch_related(
            "status_history"
        )
        return Response(QuoteRequestSerializer(quotes, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(request=SubmitQuoteSerializer, responses={201: QuoteRequestSerializer})
    def post(self, request: Request) -> Response:
        serializer = SubmitQuoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            quote = submit_quote_request(
                user=request.user,
                configuration_id=str(serializer.validated_data["configuration_id"]),
                customer_notes=serializer.validated_data["customer_notes"],
            )
        except ModelFilePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except ModelFileStateError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(QuoteRequestSerializer(quote).data, status=status.HTTP_201_CREATED)


class CustomerQuoteDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=QuoteRequestSerializer)
    def get(self, request: Request, quote_id: str) -> Response:
        quote = get_object_or_404(
            QuoteRequest.objects.prefetch_related("status_history"), id=quote_id
        )
        try:
            assert_quote_access(quote, user=request.user)
        except QuotePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(QuoteRequestSerializer(quote).data, status=status.HTTP_200_OK)


class CustomerQuoteAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=QuoteRequestSerializer)
    def post(self, request: Request, quote_id: str) -> Response:
        quote = get_object_or_404(QuoteRequest, id=quote_id)
        try:
            updated = accept_quote(quote=quote, user=request.user)
        except QuotePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except QuoteTransitionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(QuoteRequestSerializer(updated).data, status=status.HTTP_200_OK)


class CustomerQuoteRevisionView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=RequestRevisionSerializer, responses=QuoteRequestSerializer)
    def post(self, request: Request, quote_id: str) -> Response:
        quote = get_object_or_404(QuoteRequest, id=quote_id)
        serializer = RequestRevisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = request_quote_revision(
                quote=quote,
                user=request.user,
                customer_notes=serializer.validated_data["customer_notes"],
            )
        except QuotePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except QuoteTransitionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(QuoteRequestSerializer(updated).data, status=status.HTTP_200_OK)


class CustomerQuoteRejectView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=QuoteRequestSerializer)
    def post(self, request: Request, quote_id: str) -> Response:
        quote = get_object_or_404(QuoteRequest, id=quote_id)
        try:
            updated = reject_quote(
                quote=quote, actor=request.user, reason="Customer rejected quote"
            )
        except QuotePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except QuoteTransitionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(QuoteRequestSerializer(updated).data, status=status.HTTP_200_OK)


class CustomerQuoteCheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=QuoteAddressSerializer, responses=QuoteCheckoutSerializer)
    def post(self, request: Request, quote_id: str) -> Response:
        refuse_while_paused(request.user)
        quote = get_object_or_404(QuoteRequest, id=quote_id)
        serializer = QuoteAddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        address_data = {**serializer.validated_data}
        save_address = address_data.pop("save_address")
        try:
            payload = checkout_accepted_quote(
                quote=quote,
                user=request.user,
                address_data=address_data,
            )
        except QuotePermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except (QuoteTransitionError, ModelFileStateError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except (TimeoutError, OSError):
            return Response(
                {"detail": "Payment is temporarily unavailable. You can retry this quotation."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if save_address:
            remember_delivery_address(user=request.user, address_data=address_data)
        return Response(payload, status=status.HTTP_200_OK)


class AdminQuoteListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(responses=QuoteRequestSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = QuoteRequest.objects.prefetch_related("status_history").all()
        status_filter = request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        return Response(QuoteRequestSerializer(qs[:50], many=True).data, status=status.HTTP_200_OK)


class AdminQuoteReviewView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=QuoteRequestSerializer)
    def post(self, request: Request, quote_id: str) -> Response:
        quote = get_object_or_404(QuoteRequest, id=quote_id)
        try:
            updated = start_quote_review(quote=quote, actor=request.user)
        except QuoteTransitionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(QuoteRequestSerializer(updated).data, status=status.HTTP_200_OK)


class AdminQuoteSendView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(request=SendManualQuoteSerializer, responses=QuoteRequestSerializer)
    def post(self, request: Request, quote_id: str) -> Response:
        quote = get_object_or_404(QuoteRequest, id=quote_id)
        serializer = SendManualQuoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = send_manual_quote(
                quote=quote,
                actor=request.user,
                **serializer.validated_data,
            )
        except QuoteTransitionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(QuoteRequestSerializer(updated).data, status=status.HTTP_200_OK)


class AdminQuoteRejectView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_quotation"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=QuoteRequestSerializer)
    def post(self, request: Request, quote_id: str) -> Response:
        quote = get_object_or_404(QuoteRequest, id=quote_id)
        reason = str(request.data.get("reason", "Rejected by quotation manager"))
        try:
            updated = reject_quote(quote=quote, actor=request.user, reason=reason)
        except QuoteTransitionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(QuoteRequestSerializer(updated).data, status=status.HTTP_200_OK)
