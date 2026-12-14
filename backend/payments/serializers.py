"""Response shapes of the payment API, published in the OpenAPI schema for the typed client."""

from rest_framework import serializers


class CheckoutPaymentSerializer(serializers.Serializer):
    """What the browser needs to open the payment window."""

    provider_order_id = serializers.CharField()
    amount_paise = serializers.IntegerField()
    currency = serializers.CharField()
    status = serializers.CharField()
    checkout_key = serializers.CharField(allow_blank=True)


class InitiatedPaymentSerializer(serializers.Serializer):
    provider_order_id = serializers.CharField()
    amount_inr = serializers.DecimalField(max_digits=12, decimal_places=2)
    currency = serializers.CharField()
    status = serializers.CharField()


class VerifiedPaymentSerializer(serializers.Serializer):
    status = serializers.CharField()
    provider_order_id = serializers.CharField()
    provider_payment_id = serializers.CharField()


class ReconciliationMismatchSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    payment_id = serializers.IntegerField()
    provider_payment_id = serializers.CharField(allow_blank=True)
    local_status = serializers.CharField()
    provider_status = serializers.CharField()
    local_amount_paise = serializers.IntegerField()
    provider_amount_paise = serializers.IntegerField()
    resolved = serializers.BooleanField()
    created_at = serializers.DateTimeField()
