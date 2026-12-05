from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from cart.services import get_or_create_cart
from checkout import services
from checkout.models import CheckoutSession
from checkout.serializers import CheckoutSessionSerializer, SellerSettingsSerializer
from integrations.payment import get_payment_provider
from orders.serializers import OrderSerializer


class CheckoutSessionCreateView(APIView):
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        cart = get_or_create_cart(request._request)
        customer_email = str(request.data.get("customer_email", "")).strip()
        address_data = request.data.get("address") or {}
        required_keys = ("recipient_name", "phone", "line1", "city", "state", "pin_code")
        missing = any(not str(address_data.get(k, "")).strip() for k in required_keys)
        if not customer_email or missing:
            return Response(
                {
                    "detail": (
                        "customer_email and complete address (including pin_code) are required."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_id = request.user.pk if getattr(request.user, "is_authenticated", False) else None
        try:
            session = services.create_checkout_session(
                cart=cart,
                customer_email=customer_email,
                address_data={k: str(address_data.get(k, "")) for k in (*required_keys, "line2")},
                coupon_code=str(request.data.get("coupon_code", "")),
                user_id=user_id,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CheckoutSessionSerializer(session).data, status=status.HTTP_201_CREATED)


class CheckoutSessionConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request: Request, session_token: str) -> Response:
        cart = get_or_create_cart(request._request)
        acknowledge = bool(request.data.get("acknowledge_changes", False))
        try:
            order = services.confirm_checkout_session(
                session_token=session_token,
                cart=cart,
                acknowledge_changes=acknowledge,
                actor=request.user,
            )
        except CheckoutSession.DoesNotExist:
            return Response(
                {"detail": "Checkout session not found."}, status=status.HTTP_404_NOT_FOUND
            )
        except services.CheckoutChangedError as exc:
            return Response(
                {
                    "detail": str(exc),
                    "changes": exc.changes,
                    "session": CheckoutSessionSerializer(exc.session).data,
                },
                status=status.HTTP_409_CONFLICT,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)

        payment_order = get_payment_provider().create_order(
            amount_paise=int(order.total_inr * 100),
            currency="INR",
            receipt=order.order_number,
        )
        return Response(
            {
                "order": OrderSerializer(order).data,
                "payment": {
                    "provider_order_id": payment_order.provider_order_id,
                    "amount_paise": payment_order.amount_paise,
                    "currency": payment_order.currency,
                },
            },
            status=status.HTTP_200_OK,
        )


class AdminSellerSettingsView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_finance"

    def get(self, request: Request) -> Response:
        return Response(SellerSettingsSerializer(services.get_seller_settings()).data)

    def patch(self, request: Request) -> Response:
        settings_obj = services.get_seller_settings()
        serializer = SellerSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
