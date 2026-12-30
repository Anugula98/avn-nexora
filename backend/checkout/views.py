from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import prefetch_related_objects
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from accounts.services import remember_delivery_address
from cart.services import get_or_create_cart
from checkout import services
from checkout.models import CheckoutSession
from checkout.response_schemas import ConfirmedCheckoutSerializer
from checkout.sellers import get_default_seller, save_seller
from checkout.serializers import CheckoutSessionSerializer, SellerSettingsSerializer
from common import alarms
from common.addresses import clean_delivery_address
from common.ordering import refuse_while_paused
from integrations.payment import get_checkout_provider
from orders.serializers import OrderSerializer
from orders.services import UNPAID_ORDER_KEY
from payments.services import checkout_payment_payload, initiate_payment


class CheckoutSessionCreateView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: CheckoutSessionSerializer})
    def post(self, request: Request) -> Response:
        refuse_while_paused(request.user)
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

        try:
            address = clean_delivery_address(
                {k: str(address_data.get(k, "")) for k in (*required_keys, "line2")}
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)

        user_id = request.user.pk if getattr(request.user, "is_authenticated", False) else None
        try:
            session = services.create_checkout_session(
                cart=cart,
                customer_email=customer_email,
                address_data=address,
                coupon_code=str(request.data.get("coupon_code", "")),
                user_id=user_id,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CheckoutSessionSerializer(session).data, status=status.HTTP_201_CREATED)


class CheckoutSessionConfirmView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=ConfirmedCheckoutSerializer)
    def post(self, request: Request, session_token: str) -> Response:
        refuse_while_paused(request.user)
        provider = get_checkout_provider()
        if provider is None:
            alarms.payment_provider_failed()
            return Response(
                {"detail": "Online payment is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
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

        # The cart page finds the order again if the customer leaves before paying.
        request.session[UNPAID_ORDER_KEY] = order.order_number
        if request.data.get("save_address") is True:
            session = CheckoutSession.objects.get(session_token=session_token)
            remember_delivery_address(user=request.user, address_data=session.address_json)

        try:
            payment = initiate_payment(order=order, provider=provider)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        except OSError as exc:  # also timeouts and refusals
            alarms.payment_provider_failed(exc)
            return Response(
                {"detail": "The order was saved. Retry to reopen payment."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        prefetch_related_objects(
            [order], "lines__variant__product__media_links__media_asset", "status_history"
        )
        return Response(
            {
                "order": OrderSerializer(order).data,
                "payment": checkout_payment_payload(payment, provider),
            },
            status=status.HTTP_200_OK,
        )


class AdminSellerSettingsView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_finance"

    @extend_schema(responses=SellerSettingsSerializer)
    def get(self, request: Request) -> Response:
        return Response(SellerSettingsSerializer(get_default_seller()).data)

    @extend_schema(request=SellerSettingsSerializer, responses=SellerSettingsSerializer)
    def patch(self, request: Request) -> Response:
        settings_obj = get_default_seller()
        serializer = SellerSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        for name, value in serializer.validated_data.items():
            setattr(settings_obj, name, value)
        save_seller(settings_obj, actor=request.user)
        return Response(SellerSettingsSerializer(settings_obj).data)
