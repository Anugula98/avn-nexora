from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from cart.serializers import CartSummarySerializer
from checkout.serializers import PublicSellerSerializer
from common.addresses import clean_delivery_address
from orders.models import Order, OrderAddress, OrderLine, OrderStatusHistory


class OrderLineSerializer(serializers.ModelSerializer):
    """The line as it was sold, plus the product's page and picture as they are now."""

    product_slug = serializers.SerializerMethodField()
    product_type = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = OrderLine
        fields = [
            "id",
            "variant_id",
            "sku",
            "name",
            "variant_title",
            "personal_text",
            "quantity",
            "unit_price_inr",
            "gst_rate",
            "hsn_code",
            "line_total_inr",
            "product_slug",
            "product_type",
            "image_url",
        ]
        read_only_fields = fields

    def get_product_slug(self, line: OrderLine) -> str:
        """Empty for a custom print, and for a product that is no longer in the shop."""
        product = line.variant.product if line.variant else None
        return product.slug if product and product.is_active else ""

    def get_product_type(self, line: OrderLine) -> str:
        return line.variant.product.product_type if line.variant else ""

    def get_image_url(self, line: OrderLine) -> str:
        return line.variant.picture_url() if line.variant else ""


class OrderAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderAddress
        fields = [
            "recipient_name",
            "phone",
            "line1",
            "line2",
            "city",
            "state",
            "pin_code",
        ]
        read_only_fields = fields


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ["from_status", "to_status", "reason", "created_at"]
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer):
    channel: serializers.SlugRelatedField = serializers.SlugRelatedField(
        slug_field="code", read_only=True
    )
    seller = PublicSellerSerializer(read_only=True)
    lines = OrderLineSerializer(many=True, read_only=True)
    shipping_address = OrderAddressSerializer(read_only=True)
    status_history = OrderStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "lookup_token",
            "customer_name",
            "customer_email",
            "channel",
            "seller",
            "status",
            "subtotal_inr",
            "discount_inr",
            "tax_inr",
            "shipping_inr",
            "total_inr",
            "estimated_days",
            "expected_delivery_date",
            "lines",
            "shipping_address",
            "status_history",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class OrderRefundSerializer(serializers.Serializer):
    amount_inr = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    status = serializers.ChoiceField(choices=["pending", "processed"], read_only=True)
    created_at = serializers.DateTimeField(read_only=True)


class OrderDetailSerializer(OrderSerializer):
    """One order with its refunds. Lists leave them out: they would cost a query per order."""

    refunds = serializers.SerializerMethodField()
    can_pay_online = serializers.SerializerMethodField()
    can_change_address = serializers.SerializerMethodField()

    class Meta(OrderSerializer.Meta):
        fields = [*OrderSerializer.Meta.fields, "refunds", "can_pay_online", "can_change_address"]
        read_only_fields = fields

    def get_can_pay_online(self, order: Order) -> bool:
        """Waits for a payment by the customer. A company pays its order by bank transfer."""
        from b2b.services import get_company_order_terms

        return (
            order.status == Order.STATUS_PENDING_PAYMENT
            and order.pk not in get_company_order_terms([order.pk])
        )

    def get_can_change_address(self, order: Order) -> bool:
        from orders.services import can_change_address

        return hasattr(order, "shipping_address") and can_change_address(order)

    @extend_schema_field(OrderRefundSerializer(many=True))
    def get_refunds(self, order: Order) -> list[dict]:
        """Oldest first. A failed refund is left out: the customer did not get that money."""
        from payments.models import Refund

        refunds = (
            Refund.objects.filter(payment__order_id=order.pk)
            .exclude(status=Refund.STATUS_FAILED)
            .order_by("created_at", "pk")
        )
        return list(OrderRefundSerializer(refunds, many=True).data)


class AdminOrderAddressUpdateSerializer(serializers.Serializer):
    recipient_name = serializers.CharField(max_length=150, required=False)
    phone = serializers.CharField(max_length=20, required=False)
    line1 = serializers.CharField(max_length=255, required=False)
    line2 = serializers.CharField(max_length=255, required=False, allow_blank=True)
    city = serializers.CharField(max_length=100, required=False)
    state = serializers.CharField(max_length=100, required=False)
    pin_code = serializers.RegexField(r"^\d{6}$", required=False)


class DeliveryAddressSerializer(serializers.ModelSerializer):
    """A complete delivery address from the customer, by the same rules as at checkout."""

    class Meta:
        model = OrderAddress
        fields = OrderAddressSerializer.Meta.fields

    def validate(self, attrs: dict[str, str]) -> dict[str, str]:
        try:
            return clean_delivery_address({"line2": "", **attrs})
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"detail": exc.message}) from exc


class AdminOrderUpdateSerializer(serializers.Serializer):
    customer_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    estimated_days = serializers.IntegerField(
        min_value=1, max_value=90, required=False, allow_null=True
    )
    expected_delivery_date = serializers.DateField(required=False, allow_null=True)
    shipping_address = AdminOrderAddressUpdateSerializer(required=False)


class UnpaidOrderSerializer(serializers.Serializer):
    order = OrderDetailSerializer(allow_null=True)


class ReturnedToCartSerializer(serializers.Serializer):
    cart = CartSummarySerializer()
    missed = serializers.ListField(child=serializers.CharField())
