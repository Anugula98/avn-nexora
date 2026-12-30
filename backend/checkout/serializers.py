from copy import copy
from datetime import date, timedelta
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from checkout.models import SHOP_NAME, CheckoutSession, Seller
from checkout.sellers import hide_legal_name


def public_seller(details: dict[str, Any], seller: Seller) -> dict[str, Any]:
    """``details`` for the order and invoice pages. The legal name only where staff allow it.

    ``details`` can be older than ``seller``: an invoice keeps the names it was issued with.
    """
    names = Seller(
        legal_name=details["legal_name"],
        trade_name=details["trade_name"] or SHOP_NAME,
        legal_name_places=seller.legal_name_places,
    )
    allowed = names.shows_legal_name(Seller.PLACE_ORDERS)
    return {
        **details,
        "legal_name": details["legal_name"] if allowed else "",
        "trade_name": names.company_name,
        "address": hide_legal_name(details["address"], names, Seller.PLACE_ORDERS),
    }


class CheckoutSessionSerializer(serializers.ModelSerializer):
    expected_delivery_date = serializers.SerializerMethodField()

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
            "expected_delivery_date",
            "status",
            "confirmed_order_id",
        ]

    def get_expected_delivery_date(self, session: CheckoutSession) -> date:
        """The day the order gets when it is placed today."""
        return timezone.localdate() + timedelta(days=session.estimated_days)


class PublicSellerSerializer(serializers.ModelSerializer):
    """The seller as customers see it. Bank details, PAN and internal notes stay private."""

    class Meta:
        model = Seller
        fields = ["legal_name", "trade_name", "gstin", "state_name", "address"]
        read_only_fields = fields

    def to_representation(self, instance: Seller) -> dict[str, Any]:
        return public_seller(super().to_representation(instance), instance)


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
