"""Response shape of a confirmed checkout, published in the OpenAPI schema."""

from rest_framework import serializers

from orders.serializers import OrderSerializer
from payments.serializers import CheckoutPaymentSerializer


class ConfirmedCheckoutSerializer(serializers.Serializer):
    order = OrderSerializer()
    payment = CheckoutPaymentSerializer()
