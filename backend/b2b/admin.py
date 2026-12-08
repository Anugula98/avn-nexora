from django.contrib import admin
from unfold.admin import ModelAdmin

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
from common.admin_mixins import CSVAdminMixin


@admin.register(Organisation)
class OrganisationAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("legal_name", "gstin", "state", "status", "created_at")
    list_filter = ("status", "state")
    search_fields = ("legal_name", "gstin")


@admin.register(OrganisationMembership)
class OrganisationMembershipAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("organisation", "user", "role", "is_active")
    list_filter = ("role", "is_active")


@admin.register(BulkPriceTier)
class BulkPriceTierAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("variant_id", "min_quantity", "unit_price_inr", "is_active")


@admin.register(OrganisationPriceListItem)
class OrganisationPriceListItemAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "organisation",
        "variant_id",
        "min_quantity",
        "negotiated_unit_price_inr",
        "is_active",
    )


@admin.register(RequestForQuote)
class RequestForQuoteAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "rfq_number",
        "organisation",
        "title",
        "status",
        "quoted_total_inr",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("rfq_number", "title")


@admin.register(RFQLineItem)
class RFQLineItemAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("rfq", "variant_id", "description", "quantity", "quoted_unit_price_inr")


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("po_number", "organisation", "status", "payment_terms", "total_inr", "order_id")
    list_filter = ("status", "payment_terms")
    search_fields = ("po_number",)


@admin.register(PurchaseOrderLineItem)
class PurchaseOrderLineItemAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("purchase_order", "variant_id", "description", "quantity", "line_total_inr")


@admin.register(RFQAttachment)
class RFQAttachmentAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("rfq", "file_name", "uploaded_by", "created_at")


@admin.register(RFQMessage)
class RFQMessageAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("rfq", "sender", "is_staff", "created_at")


@admin.register(EnterpriseEnquiry)
class EnterpriseEnquiryAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("company_name", "contact_name", "enquiry_type", "status", "assigned_to")
    list_filter = ("enquiry_type", "status")
