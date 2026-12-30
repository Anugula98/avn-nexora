from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Sum
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from cart import services
from cart.models import WishlistItem
from cart.serializers import (
    CartBadgesSerializer,
    CartSummarySerializer,
    WishlistItemSerializer,
)
from common.ordering import ordering_paused

LINE = OpenApiParameter(
    "line", OpenApiTypes.INT, required=False,
    description="Only this line of the cart. Without it, every line of the product.",
)


def _line(request: Request) -> int | None:
    value = request.query_params.get("line")
    if value is None:
        return None
    # A line that cannot be read is no line of the cart, never "every line".
    return int(value) if value.isascii() and value.isdigit() and len(value) < 19 else 0


class CartView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=CartSummarySerializer)
    def get(self, request: Request) -> Response:
        cart = services.get_or_create_cart(request._request)
        return Response(services.get_cart_summary(cart))


class CartBadgeView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=CartBadgesSerializer)
    def get(self, request: Request) -> Response:
        cart = services.get_existing_cart(request._request)
        quantities = (
            cart.items.aggregate(count=Sum("quantity", default=0)) if cart else {"count": 0}
        )
        return Response(
            {
                "authenticated": bool(request.user.is_authenticated),
                "cart_count": quantities["count"],
                "wishlist_count": (
                    WishlistItem.objects.filter(user_id=request.user.pk).count()
                    if request.user.is_authenticated else 0
                ),
                "ordering_paused": ordering_paused(request.user),
            },
            headers={"Cache-Control": "private, no-store"},
        )


class CartItemAddUpdateView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=CartSummarySerializer)
    def post(self, request: Request) -> Response:
        try:
            variant_id = int(request.data["variant_id"])
            quantity = int(request.data.get("quantity", 1))
            line = request.data.get("line_id")
            line_id = None if line is None else int(line)
        except (KeyError, TypeError, ValueError):
            return Response(
                {"detail": "variant_id, quantity and line_id must be whole numbers."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        text = request.data.get("personal_text")
        cart = services.get_or_create_cart(request._request)
        try:
            services.add_or_update_cart_item(
                cart=cart, variant_id=variant_id, quantity=quantity,
                personal_text=None if text is None else str(text), line_id=line_id,
                add=request.data.get("add") is True,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(services.get_cart_summary(cart), status=status.HTTP_200_OK)


class CartItemDeleteView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(parameters=[LINE], responses={200: CartSummarySerializer})
    def delete(self, request: Request, variant_id: int) -> Response:
        cart = services.get_or_create_cart(request._request)
        services.remove_cart_item(cart=cart, variant_id=variant_id, line_id=_line(request))
        return Response(services.get_cart_summary(cart), status=status.HTTP_200_OK)


class CartItemSaveForLaterView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[LINE], request=OpenApiTypes.OBJECT, responses=CartSummarySerializer)
    def post(self, request: Request, variant_id: int) -> Response:
        cart = services.get_or_create_cart(request._request)
        try:
            services.save_cart_item_for_later(
                cart=cart, variant_id=variant_id, user_id=request.user.pk, line_id=_line(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(services.get_cart_summary(cart))


class WishlistListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=WishlistItemSerializer(many=True))
    def get(self, request: Request) -> Response:
        return Response(services.list_wishlist(request.user.pk))

    @extend_schema(
        request=OpenApiTypes.OBJECT, responses={201: WishlistItemSerializer(many=True)}
    )
    def post(self, request: Request) -> Response:
        try:
            variant_id = int(request.data["variant_id"])
        except (KeyError, TypeError, ValueError):
            return Response(
                {"detail": "variant_id is required."}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            services.add_to_wishlist(user_id=request.user.pk, variant_id=variant_id)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(services.list_wishlist(request.user.pk), status=status.HTTP_201_CREATED)


class WishlistDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={204: None})
    def delete(self, request: Request, variant_id: int) -> Response:
        services.remove_from_wishlist(user_id=request.user.pk, variant_id=variant_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
