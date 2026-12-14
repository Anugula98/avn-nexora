from __future__ import annotations

from rest_framework import serializers

from checkout.serializers import PublicSellerSerializer
from orders.models import Order, OrderAddress, OrderLine, OrderStatusHistory


class OrderLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderLine
        fields = [
            "id",
            "variant_id",
            "sku",
            "name",
            "variant_title",
            "quantity",
            "unit_price_inr",
            "gst_rate",
            "hsn_code",
            "line_total_inr",
        ]
        read_only_fields = fields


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
        fields = ["from_status", "to_status", "actor_email", "reason", "created_at"]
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
            "customer_email",
            "channel",
            "seller",
            "status",
            "subtotal_inr",
            "discount_inr",
            "tax_inr",
            "shipping_inr",
            "total_inr",
            "lines",
            "shipping_address",
            "status_history",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
