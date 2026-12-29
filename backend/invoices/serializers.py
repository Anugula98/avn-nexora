"""Response shapes of the invoice API, published in the OpenAPI schema for the typed client."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from checkout.serializers import PublicSellerSerializer, public_seller
from invoices.models import Invoice


class CustomerInvoiceSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    seller = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "order_id",
            "order_number",
            "issued_at",
            "total_inr",
            "seller",
        ]

    @extend_schema_field(PublicSellerSerializer)
    def get_seller(self, invoice: Invoice) -> dict[str, Any]:
        # The details the invoice was issued with, not the seller's current ones.
        snapshot = invoice.seller_snapshot
        details = {name: snapshot.get(name, "") for name in PublicSellerSerializer.Meta.fields}
        return public_seller(details, invoice.seller)


class InvoiceDownloadLinkSerializer(serializers.Serializer):
    download_url = serializers.CharField()


class GSTSummarySerializer(serializers.Serializer):
    financial_year = serializers.CharField()
    net_total_inr = serializers.CharField()
    net_cgst_inr = serializers.CharField()
    net_sgst_inr = serializers.CharField()
    net_igst_inr = serializers.CharField()
    invoice_count = serializers.CharField()
    credit_note_count = serializers.CharField()
