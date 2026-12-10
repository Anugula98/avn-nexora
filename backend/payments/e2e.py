"""Fake hosted checkout for the end-to-end stack only (config.settings.e2e).

Razorpay's checkout window cannot run against the fake provider, so the e2e frontend asks this
endpoint for the result a customer would produce:

* ``success``: a payment proof signed by FakePaymentProvider, which the browser then sends to
  the real ``/payments/verify/`` endpoint;
* ``failure``: a signed ``payment.failed`` event, handled exactly like a gateway webhook.

The URL is only routed when ``settings.E2E`` is true, and the view refuses otherwise.
"""

import uuid

from django.conf import settings
from django.http import Http404
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from integrations.payment import FakePaymentProvider
from payments import services
from payments.models import Payment
from payments.tasks import process_payment_event_task


class E2ESimulatePaymentView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(exclude=True, request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        if not getattr(settings, "E2E", False):
            raise Http404
        provider_order_id = str(request.data.get("provider_order_id", "")).strip()
        outcome = str(request.data.get("outcome", ""))
        if outcome not in ("success", "failure"):
            return Response({"detail": "outcome must be success or failure."}, status=400)
        if not Payment.objects.filter(
            provider_order_id=provider_order_id, provider="fakepaymentprovider"
        ).exists():
            return Response({"detail": "Unknown fake payment order."}, status=404)

        provider_payment_id = f"pay_fake_{uuid.uuid4().hex[:12]}"
        if outcome == "success":
            signature = FakePaymentProvider().sign_payment(provider_order_id, provider_payment_id)
            return Response(
                {
                    "provider_order_id": provider_order_id,
                    "provider_payment_id": provider_payment_id,
                    "signature": signature,
                }
            )

        event, created = services.record_webhook_event(
            idempotency_key=f"payment.failed:{provider_order_id}:{provider_payment_id}",
            event_type="payment.failed",
            provider_order_id=provider_order_id,
            provider_payment_id=provider_payment_id,
        )
        if created and event is not None:
            process_payment_event_task.delay(event.pk)
        return Response({"status": "failed"}, status=status.HTTP_200_OK)
