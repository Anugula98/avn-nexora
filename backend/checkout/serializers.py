from copy import copy
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from checkout.models import CheckoutSession, Seller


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


class PublicSellerSerializer(serializers.ModelSerializer):
    """The seller as customers see it. Bank details, PAN and internal notes stay private."""

    class Meta:
        model = Seller
        fields = ["legal_name", "trade_name", "gstin", "state_name", "address"]
        read_only_fields = fields


class SellerSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seller
        fields = [
            "legal_name",
            "trade_name",
            "gstin",
            "pan",
            "state_name",
            "state_code",
            "address",
            "city",
            "contact_email",
            "contact_phone",
            "support_hours",
            "bank_ifsc",
            "bank_name",
            "bank_city",
            "bank_branch",
            "bank_account_name",
            "bank_account_number",
            "bank_account_type",
            "bank_effective_date",
            "bank_details",
            "invoice_prefix",
            "credit_note_prefix",
            "invoice_footer",
            "requires_professional_review",
        ]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        seller = copy(self.instance) if isinstance(self.instance, Seller) else Seller()
        for name, value in attrs.items():
            setattr(seller, name, value)
        try:
            seller.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        # clean() tidies both numbers and fills the PAN in from the GSTIN.
        return {**attrs, "gstin": seller.gstin, "pan": seller.pan}
