"""Response shapes of the cart API, published in the OpenAPI schema for the typed client.

The views return the dictionaries built in ``cart.services``; ``test_response_contract.py``
checks that those match these shapes.
"""

from rest_framework import serializers


class CartItemSerializer(serializers.Serializer):
    # A personalised product has one line per text, so the variant does not name a line.
    line_id = serializers.IntegerField()
    variant_id = serializers.IntegerField()
    sku = serializers.CharField()
    title = serializers.CharField()
    product_name = serializers.CharField()
    product_slug = serializers.CharField()
    quantity = serializers.IntegerField()
    unit_price_inr = serializers.DecimalField(max_digits=12, decimal_places=2)
    gst_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    line_total_inr = serializers.DecimalField(max_digits=12, decimal_places=2)
    stock_status = serializers.CharField()
    product_type = serializers.CharField()
    # Empty without a picture; the shop then draws a spool in this colour.
    image_url = serializers.CharField(allow_blank=True)
    colour_hex = serializers.CharField(allow_blank=True)
    # The label is empty for a product without a text of the customer's own.
    personal_text_label = serializers.CharField(allow_blank=True)
    personal_text = serializers.CharField(allow_blank=True)


class CartSummarySerializer(serializers.Serializer):
    cart_id = serializers.IntegerField()
    items = CartItemSerializer(many=True)  # type: ignore[assignment]
    subtotal_inr = serializers.DecimalField(max_digits=12, decimal_places=2)
    warnings = serializers.ListField(child=serializers.CharField())
    # Delhivery's price for the cart's weight; null when the courier prices only at checkout.
    delivery_from_inr = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    # Delivery is free from this subtotal on; null when it never is.
    free_delivery_from_inr = serializers.DecimalField(
        max_digits=10, decimal_places=2, allow_null=True
    )


class CartBadgesSerializer(serializers.Serializer):
    authenticated = serializers.BooleanField()
    cart_count = serializers.IntegerField()
    wishlist_count = serializers.IntegerField()
    # The shop hides its buy buttons while this is true (common/ordering.py).
    ordering_paused = serializers.BooleanField()


class WishlistItemSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    sku = serializers.CharField()
    title = serializers.CharField()
    product_name = serializers.CharField()
    product_slug = serializers.CharField()
    price_inr = serializers.DecimalField(max_digits=12, decimal_places=2)
    gst_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    stock_status = serializers.CharField()
    product_type = serializers.CharField()
    image_url = serializers.CharField(allow_blank=True)
