from __future__ import annotations

import json
import logging

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from common import alarms
from common.ordering import refuse_while_paused
from common.queueing import QUEUE_ERRORS
from integrations.payment import get_checkout_provider, get_payment_provider
from orders.services import get_order_for_lookup
from payments import services
from payments.models import ReconciliationMismatch
from payments.serializers import (
    InitiatedPaymentSerializer,
    ReconciliationMismatchSerializer,
    VerifiedPaymentSerializer,
)
from payments.tasks import EventNotReadyError, process_payment_event_task

logger = logging.getLogger(__name__)


def payment_unavailable(error: OSError | None = None) -> Response:
    alarms.payment_provider_failed(error)
    return Response(
        {"detail": "Payment gateway is temporarily unavailable. Please retry."},
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


class InitiatePaymentView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=InitiatedPaymentSerializer)
    def post(self, request: Request, order_number: str) -> Response:
        refuse_while_paused(request.user)
        # Ownership is checked for every provider (F4): the order's owner, its email or its token.
        order = get_order_for_lookup(
            order_number=order_number,
            user=request.user,
            email=str(request.data.get("email", "")),
            token=str(request.data.get("token", "")),
        )
        if order is None:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
        if getattr(settings, "REQUIRE_RAZORPAY", False) and get_checkout_provider() is None:
            return payment_unavailable()
        provider = get_payment_provider()
        try:
            payment = services.initiate_payment(order=order, provider=provider)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        except OSError as exc:  # also timeouts and refusals
            return payment_unavailable(exc)
        return Response(
            {
                **services.checkout_payment_payload(payment, provider),
                "amount_inr": str(payment.amount_inr),
            },
            status=status.HTTP_200_OK,
        )


class VerifyPaymentView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=VerifiedPaymentSerializer)
    def post(self, request: Request) -> Response:
        provider = get_checkout_provider()
        if provider is None:
            return payment_unavailable()
        provider_order_id = str(request.data.get("provider_order_id", "")).strip()
        provider_payment_id = str(request.data.get("provider_payment_id", "")).strip()
        signature = str(request.data.get("signature", "")).strip()
        if not provider_order_id or not provider_payment_id or not signature:
            return Response(
                {"detail": ("provider_order_id, provider_payment_id, and signature are required.")},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            payment = services.verify_and_capture_payment(
                provider_order_id=provider_order_id,
                provider_payment_id=provider_payment_id,
                signature=signature,
                actor=request.user,
                provider=provider,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        except OSError as exc:  # also timeouts and refusals
            return payment_unavailable(exc)
        return Response(
            {
                "status": payment.status,
                "provider_order_id": payment.provider_order_id,
                "provider_payment_id": payment.provider_payment_id,
            },
            status=status.HTTP_200_OK,
        )


@method_decorator(csrf_exempt, name="dispatch")
class PaymentWebhookView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        raw_body = request._request.body
        signature = str(request.META.get("HTTP_X_RAZORPAY_SIGNATURE", ""))
        prov = get_checkout_provider()
        if prov is None:
            return payment_unavailable()
        if not prov.verify_webhook(raw_body, signature):
            alarms.webhook_refused("payment")
            return Response(
                {"detail": "Invalid webhook signature."}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return Response({"detail": "Invalid JSON."}, status=status.HTTP_400_BAD_REQUEST)

        event_type = str(payload.get("event", ""))
        entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
        refund = payload.get("payload", {}).get("refund", {}).get("entity", {})
        provider_order_id = str(entity.get("order_id", ""))
        provider_payment_id = str(entity.get("id", "") or refund.get("payment_id", ""))
        provider_refund_id = str(refund.get("id", ""))
        idem_key = str(
            request.META.get("HTTP_X_RAZORPAY_EVENT_ID")
            or payload.get("event_id")
            or f"{event_type}:{provider_order_id}:{provider_payment_id}:{provider_refund_id}"
        )

        event, created = services.record_webhook_event(
            idempotency_key=idem_key,
            event_type=event_type,
            provider_order_id=provider_order_id,
            provider_payment_id=provider_payment_id,
            provider_refund_id=provider_refund_id,
        )
        if not created:
            # The gateway resends after an error. If the first delivery was stored but never
            # processed, process it now; processing is idempotent, so an overlap is harmless.
            event = services.get_unprocessed_event(idem_key)
        if event is None:
            return Response({"status": "duplicate_ignored"}, status=status.HTTP_200_OK)

        try:
            process_payment_event_task.delay(event.pk)
        except EventNotReadyError:
            pass  # only when tasks run in-process: the event stays stored for reconciliation
        except QUEUE_ERRORS:
            logger.exception("No queue: processing payment event %s in the request", event.pk)
            services.process_payment_event(event.pk)
        return Response({"status": "accepted"}, status=status.HTTP_200_OK)


class AdminReconciliationListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_finance"

    @extend_schema(responses=ReconciliationMismatchSerializer(many=True))
    def get(self, request: Request) -> Response:
        rows = ReconciliationMismatch.objects.select_related("payment").all()[:100]
        return Response(
            [
                {
                    "id": r.pk,
                    "payment_id": r.payment_id,
                    "provider_payment_id": r.payment.provider_payment_id,
                    "local_status": r.local_status,
                    "provider_status": r.provider_status,
                    "local_amount_paise": r.local_amount_paise,
                    "provider_amount_paise": r.provider_amount_paise,
                    "resolved": r.resolved,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]
        )
