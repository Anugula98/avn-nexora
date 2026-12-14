from __future__ import annotations

from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers

from b2b.models import (
    BulkPriceTier,
    EnterpriseEnquiry,
    Organisation,
    OrganisationMembership,
    OrganisationPriceListItem,
    PurchaseOrder,
    PurchaseOrderLineItem,
    RequestForQuote,
    RFQAttachment,
    RFQLineItem,
    RFQMessage,
)


class OrganisationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organisation
        fields = [
            "id",
            "legal_name",
            "gstin",
            "address_line1",
            "address_line2",
            "city",
            "state",
            "pin_code",
            "status",
            "credit_terms_enabled",
            "verified_at",
            "created_at",
        ]
        read_only_fields = ["id", "status", "credit_terms_enabled", "verified_at", "created_at"]


class RegisterOrganisationSerializer(serializers.Serializer):
    legal_name = serializers.CharField(max_length=200)
    gstin = serializers.CharField(max_length=15)
    address_line1 = serializers.CharField(max_length=255)
    address_line2 = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )
    city = serializers.CharField(max_length=100)
    state = serializers.CharField(max_length=100)
    pin_code = serializers.CharField(max_length=6)


class OrganisationMembershipSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)

    class Meta:
        model = OrganisationMembership
        fields = [
            "id",
            "user",
            "user_email",
            "role",
            "spending_limit_inr",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "user_email", "created_at"]


class MyOrganisationSerializer(serializers.Serializer):
    """Both are null for a customer who belongs to no organisation."""

    organisation = OrganisationSerializer(allow_null=True)
    membership = OrganisationMembershipSerializer(allow_null=True)


class AddMemberSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    role = serializers.ChoiceField(choices=OrganisationMembership.ROLE_CHOICES)
    spending_limit_inr = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )


class BulkPriceTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = BulkPriceTier
        fields = ["id", "variant_id", "min_quantity", "unit_price_inr", "is_active"]
        read_only_fields = ["id"]


class OrganisationPriceListItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrganisationPriceListItem
        fields = ["id", "variant_id", "min_quantity", "negotiated_unit_price_inr", "is_active"]
        read_only_fields = ["id"]


class RFQLineItemInputSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField(required=False, allow_null=True)
    description = serializers.CharField(max_length=255)
    quantity = serializers.IntegerField(min_value=1)
    target_unit_price_inr = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class SubmitRFQSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    lines = RFQLineItemInputSerializer(many=True, min_length=1)  # type: ignore[call-arg]


class RFQLineQuoteInputSerializer(serializers.Serializer):
    line_id = serializers.IntegerField()
    quoted_unit_price_inr = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)


class QuoteRFQSerializer(serializers.Serializer):
    line_quotes = RFQLineQuoteInputSerializer(many=True, min_length=1)  # type: ignore[call-arg]
    valid_until = serializers.DateTimeField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class RFQLineItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = RFQLineItem
        fields = [
            "id",
            "variant_id",
            "description",
            "quantity",
            "target_unit_price_inr",
            "quoted_unit_price_inr",
            "notes",
        ]


class RFQAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = RFQAttachment
        fields = ["id", "file_name", "storage_key", "uploaded_by", "created_at"]


class RFQMessageSerializer(serializers.ModelSerializer):
    sender_email = serializers.CharField(source="sender.email", read_only=True)

    class Meta:
        model = RFQMessage
        fields = ["id", "sender", "sender_email", "is_staff", "body", "created_at"]


class RequestForQuoteSerializer(serializers.ModelSerializer):
    lines = RFQLineItemSerializer(many=True, read_only=True)
    attachments = RFQAttachmentSerializer(many=True, read_only=True)
    messages = RFQMessageSerializer(many=True, read_only=True)

    class Meta:
        model = RequestForQuote
        fields = [
            "id",
            "rfq_number",
            "organisation",
            "requested_by",
            "title",
            "notes",
            "status",
            "quoted_total_inr",
            "valid_until",
            "quoted_at",
            "accepted_at",
            "created_at",
            "lines",
            "attachments",
            "messages",
        ]
        read_only_fields = fields


class POLineItemInputSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField(required=False, allow_null=True)
    description = serializers.CharField(max_length=255)
    quantity = serializers.IntegerField(min_value=1)
    unit_price_inr = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)


class CreatePurchaseOrderSerializer(serializers.Serializer):
    po_number = serializers.CharField(max_length=64)
    payment_terms = serializers.ChoiceField(
        choices=PurchaseOrder.PAYMENT_TERMS_CHOICES,
        default=PurchaseOrder.TERMS_PREPAID,
        required=False,
    )
    rfq_id = serializers.UUIDField(required=False, allow_null=True)
    lines = POLineItemInputSerializer(many=True, required=False)
    document_name = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )
    document_key = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class PurchaseOrderLineItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseOrderLineItem
        fields = [
            "id",
            "variant_id",
            "description",
            "quantity",
            "unit_price_inr",
            "line_total_inr",
        ]


# inventory.wms_serializers.PurchaseOrderSerializer (supplier POs) owns "PurchaseOrder".
@extend_schema_serializer(component_name="B2BPurchaseOrder")
class PurchaseOrderSerializer(serializers.ModelSerializer):
    lines = PurchaseOrderLineItemSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = [
            "id",
            "organisation",
            "po_number",
            "rfq",
            "created_by",
            "approved_by",
            "approved_at",
            "rejected_by",
            "rejection_reason",
            "status",
            "payment_terms",
            "total_inr",
            "order_id",
            "document_name",
            "document_key",
            "notes",
            "created_at",
            "lines",
        ]
        read_only_fields = fields


class CreateEnterpriseEnquirySerializer(serializers.Serializer):
    company_name = serializers.CharField(max_length=200)
    contact_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    enquiry_type = serializers.ChoiceField(
        choices=EnterpriseEnquiry.TYPE_CHOICES,
        default=EnterpriseEnquiry.TYPE_MANUFACTURING,
        required=False,
    )
    message = serializers.CharField()


class EnterpriseEnquirySerializer(serializers.ModelSerializer):
    class Meta:
        model = EnterpriseEnquiry
        fields = [
            "id",
            "company_name",
            "contact_name",
            "email",
            "phone",
            "enquiry_type",
            "message",
            "status",
            "assigned_to",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
