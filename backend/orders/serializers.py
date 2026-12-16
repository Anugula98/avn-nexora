from __future__ import annotations

from rest_framework import serializers

from checkout.serializers import PublicSellerSerializer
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
        """A picture of the variant, else the product's main one. Empty without a picture."""
        if line.variant is None:
            return ""
        links = line.variant.product.gallery()
        own = [link for link in links if link.variant_id == line.variant_id]
        shared = [link for link in links if link.variant_id is None]
        if not (own or shared):
            return ""
        picture = (own or shared)[0]
        return str(picture.thumb_url or picture.image_url)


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
