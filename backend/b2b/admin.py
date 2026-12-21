from decimal import Decimal, InvalidOperation

from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from unfold.admin import ModelAdmin, TabularInline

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
from common.admin_ops import (
    LockedFieldsMixin,
    LockedRecordsMixin,
    ReadOnlyInlineMixin,
    StaffRBACMixin,
)


@admin.register(Organisation)
class OrganisationAdmin(LockedFieldsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    locked_fields = ("status", "verified_by", "verified_at")
    view_permissions = ("accounts.manage_quotation", "accounts.manage_finance")
    list_display = ("legal_name", "gstin", "state", "status", "created_at")
    list_filter = ("status", "state")
    search_fields = ("legal_name", "gstin")
    actions = [
        *CSVAdminMixin.actions,
        "approve_organisations_action",
        "reject_organisations_action",
        "suspend_organisations_action",
    ]

    @admin.action(description="Approve selected organisations", permissions=["manage_quotation"])
    def approve_organisations_action(
        self, request: HttpRequest, queryset: QuerySet[Organisation]
    ) -> None:
        from b2b.services import verify_organisation

        updated = 0
        for org in queryset:
            try:
                verify_organisation(
                    organisation=org,
                    status=Organisation.STATUS_VERIFIED,
                    staff_user=request.user,
                )
                updated += 1
            except ValidationError as exc:
                messages.error(request, f"{org.legal_name}: {'; '.join(exc.messages)}")
        if updated:
            messages.success(request, f"Approved {updated} organisation(s).")

    @admin.action(description="Reject selected organisations", permissions=["manage_quotation"])
    def reject_organisations_action(
        self, request: HttpRequest, queryset: QuerySet[Organisation]
    ) -> None:
        from b2b.services import verify_organisation

        updated = 0
        for org in queryset:
            try:
                verify_organisation(
                    organisation=org,
                    status=Organisation.STATUS_REJECTED,
                    staff_user=request.user,
                )
                updated += 1
            except ValidationError as exc:
                messages.error(request, f"{org.legal_name}: {'; '.join(exc.messages)}")
        if updated:
            messages.success(request, f"Rejected {updated} organisation(s).")

    @admin.action(description="Suspend selected organisations", permissions=["manage_quotation"])
    def suspend_organisations_action(
        self, request: HttpRequest, queryset: QuerySet[Organisation]
    ) -> None:
        from b2b.services import verify_organisation

        organisations = list(queryset)
        for org in organisations:
            verify_organisation(
                organisation=org,
                status=Organisation.STATUS_SUSPENDED,
                staff_user=request.user,
            )
        messages.success(request, f"Suspended {len(organisations)} organisation(s).")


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


class RFQLineItemInline(ReadOnlyInlineMixin, TabularInline):
    model = RFQLineItem
    extra = 0
    fields = ("variant_id", "description", "quantity", "quoted_unit_price_inr")
    readonly_fields = fields


@admin.register(RequestForQuote)
class RequestForQuoteAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_quotation",)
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
    inlines = [RFQLineItemInline]
    actions = [*CSVAdminMixin.actions, "quote_rfq_action"]

    @admin.action(description="Send quote for selected RFQ", permissions=["manage_quotation"])
    def quote_rfq_action(
        self, request: HttpRequest, queryset: QuerySet[RequestForQuote]
    ) -> HttpResponse | None:
        from b2b.services import quote_rfq

        selected = request.POST.getlist(ACTION_CHECKBOX_NAME)
        if len(selected) != 1 or queryset.count() > 1:
            messages.error(request, "Select a single RFQ to quote.")
            return None
        rfq = (
            self.get_queryset(request)
            .select_related("organisation")
            .prefetch_related("lines")
            .filter(pk=selected[0])
            .first()
        )
        if rfq is None:
            messages.error(request, "That RFQ no longer exists.")
            return None
        if request.POST.get("apply"):
            line_quotes: list[dict[str, object]] = []
            for line in rfq.lines.all():
                raw_price = (request.POST.get(f"line_price_{line.pk}") or "").strip()
                try:
                    unit_price = Decimal(raw_price)
                except InvalidOperation:
                    messages.error(request, f"Invalid price for line '{line.description}'.")
                    return None
                line_quotes.append({"line_id": line.pk, "quoted_unit_price_inr": unit_price})
            notes = (request.POST.get("notes") or "").strip()
            try:
                rfq = quote_rfq(
                    rfq=rfq,
                    staff_user=request.user,
                    line_quotes=line_quotes,
                    notes=notes,
                )
            except ValidationError as exc:
                messages.error(request, f"RFQ {rfq.rfq_number}: {'; '.join(exc.messages)}")
                return None
            messages.success(
                request,
                f"RFQ {rfq.rfq_number} quoted for INR {rfq.quoted_total_inr}.",
            )
            return None
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "rfq": rfq,
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "title": f"Quote RFQ {rfq.rfq_number}",
        }
        return TemplateResponse(request, "admin/b2b/quote_rfq.html", context)


@admin.register(RFQLineItem)
class RFQLineItemAdmin(LockedRecordsMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("rfq", "variant_id", "description", "quantity", "quoted_unit_price_inr")


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_quotation", "accounts.manage_order")
    list_display = ("po_number", "organisation", "status", "payment_terms", "total_inr", "order_id")
    list_filter = ("status", "payment_terms")
    search_fields = ("po_number",)
    actions = [*CSVAdminMixin.actions, "convert_po_to_order_action"]

    @admin.action(description="Convert approved POs to orders", permissions=["manage_order"])
    def convert_po_to_order_action(
        self, request: HttpRequest, queryset: QuerySet[PurchaseOrder]
    ) -> None:
        from b2b.services import convert_purchase_order_to_order

        converted = 0
        for po in queryset:
            try:
                _, order = convert_purchase_order_to_order(po=po, actor=request.user)
                converted += 1
                messages.success(
                    request, f"PO {po.po_number} converted to Order {order.order_number}."
                )
            except ValidationError as exc:
                messages.error(request, f"PO {po.po_number}: {'; '.join(exc.messages)}")
        if converted == 0 and not queryset.exists():
            messages.warning(request, "No purchase orders selected.")


@admin.register(PurchaseOrderLineItem)
class PurchaseOrderLineItemAdmin(LockedRecordsMixin, CSVAdminMixin, ModelAdmin):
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
