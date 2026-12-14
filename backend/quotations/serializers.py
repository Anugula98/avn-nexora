from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from common.addresses import clean_state, validate_pin_code
from payments.serializers import CheckoutPaymentSerializer
from quotations.models import QuoteRequest, QuoteStatusHistory


class QuoteStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = QuoteStatusHistory
        fields = ["id", "from_status", "to_status", "actor_email", "reason", "created_at"]
        read_only_fields = fields


class QuoteRequestSerializer(serializers.ModelSerializer):
    status_history = QuoteStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = QuoteRequest
        fields = [
            "id",
            "quote_number",
            "customer_email",
            "configuration_id",
            "model_file_id",
            "status",
            "pricing_version",
            "auto_estimate_snapshot",
            "final_subtotal_inr",
            "gst_rate_percent",
            "gst_amount_inr",
            "shipping_inr",
            "final_total_inr",
            "staff_notes",
            "customer_notes",
            "expires_at",
            "order_id",
            "status_history",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class SubmitQuoteSerializer(serializers.Serializer):
    configuration_id = serializers.UUIDField()
    customer_notes = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )


class SendManualQuoteSerializer(serializers.Serializer):
    final_subtotal_inr = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("1.00"),
    )
    shipping_inr = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        default=Decimal("0.00"),
    )
    gst_rate_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal("0.00"),
        max_value=Decimal("28.00"),
        required=False,
        default=Decimal("18.00"),
    )
    staff_notes = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, default=""
    )
    expiry_hours = serializers.IntegerField(min_value=1, max_value=720, required=False)


class RequestRevisionSerializer(serializers.Serializer):
    customer_notes = serializers.CharField(max_length=1000)


class QuoteAddressSerializer(serializers.Serializer):
    recipient_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=20)
    line1 = serializers.CharField(max_length=255)
    line2 = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    city = serializers.CharField(max_length=100)
    state = serializers.CharField(max_length=100)
    pin_code = serializers.CharField(max_length=6, validators=[validate_pin_code])
    save_address = serializers.BooleanField(required=False, default=False)

    def validate_state(self, value: str) -> str:
        return clean_state(value)


class QuotePaymentSerializer(CheckoutPaymentSerializer):
    provider = serializers.CharField()
    amount_inr = serializers.DecimalField(max_digits=12, decimal_places=2)


class QuoteCheckoutSerializer(serializers.Serializer):
    quote_id = serializers.UUIDField()
    quote_number = serializers.CharField()
    order_id = serializers.IntegerField()
    order_number = serializers.CharField()
    payment = QuotePaymentSerializer()
