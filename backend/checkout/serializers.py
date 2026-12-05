from rest_framework import serializers

from checkout.models import CheckoutSession, SellerSettings


class CheckoutSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CheckoutSession
        fields = [
            "session_token",
            "customer_email",
            "address_json",
            "pin_code",
            "coupon_code",
            "subtotal_inr",
            "discount_inr",
            "cgst_inr",
            "sgst_inr",
            "igst_inr",
            "tax_inr",
            "shipping_inr",
            "total_inr",
            "estimated_days",
            "status",
            "confirmed_order_id",
        ]


class SellerSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SellerSettings
        fields = [
            "legal_name",
            "gstin",
            "state_name",
            "state_code",
            "address",
            "bank_details",
            "invoice_footer",
            "requires_professional_review",
        ]
