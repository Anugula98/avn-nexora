from decimal import Decimal, InvalidOperation
from typing import Any

from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.utils.html import format_html, format_html_join
from unfold.admin import ModelAdmin, TabularInline

from accounts.rbac import has_permission
from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, StaffRBACMixin
from common.private_files import private_file_link
from returns.models import (
    ReturnPhoto,
    ReturnPolicySettings,
    ReturnRequest,
    WarrantyClaim,
    WarrantyRegistration,
)


@admin.register(ReturnPolicySettings)
class ReturnPolicySettingsAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "return_window_days",
        "warranty_shipping_inr",
        "requires_legal_review",
        "updated_at",
    )


class ReturnPhotoInline(TabularInline):
    model = ReturnPhoto
    extra = 0
    can_delete = False
    fields = readonly_fields = ("file_name", "size_bytes", "created_at", "open_file")

    @admin.display(description="Photo")
    def open_file(self, obj: ReturnPhoto) -> str:
        link = private_file_link("returns-photo-download", obj.pk)
        return format_html('<a href="{}">Download</a>', link["download_url"])

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_view_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return has_permission(request.user, "accounts.manage_order") or has_permission(
            request.user, "accounts.manage_finance"
        )


@admin.register(ReturnRequest)
class ReturnRequestAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    """Returns move only through actions: approve (reverse pickup), then inspect and refund."""

    view_permissions = ("accounts.manage_order", "accounts.manage_finance")
    list_display = ("order", "customer_email", "reason", "status", "refund_amount_inr")
    list_filter = ("status",)
    search_fields = ("customer_email", "reason", "order__order_number")
    exclude = ("items_json",)  # numbers only: what_comes_back says it in words
    inlines = [ReturnPhotoInline]
    actions = [
        *CSVAdminMixin.actions,
        "approve_return_action",
        "approve_return_customer_sends_action",
        "refund_return_action",
    ]

    def get_readonly_fields(self, request: HttpRequest | None, obj: Any = None) -> list[str]:
        shown = [name for name in super().get_readonly_fields(request, obj) if name != "items_json"]
        return ["what_comes_back", *shown]

    @admin.display(description="What comes back")
    def what_comes_back(self, obj: ReturnRequest) -> str:
        from returns.services import returned_items

        return format_html_join(
            "", "<div>{}: paid ₹{}</div>", ((name, paid) for name, paid in returned_items(obj))
        ) or "-"

    @admin.action(description="Approve return (books reverse pickup)", permissions=["manage_order"])
    def approve_return_action(
        self, request: HttpRequest, queryset: QuerySet[ReturnRequest]
    ) -> None:
        self._approve(request, queryset, customer_sends=False)

    @admin.action(
        description="Approve return (customer sends it back, no pickup)",
        permissions=["manage_order"],
    )
    def approve_return_customer_sends_action(
        self, request: HttpRequest, queryset: QuerySet[ReturnRequest]
    ) -> None:
        self._approve(request, queryset, customer_sends=True)

    def _approve(
        self, request: HttpRequest, queryset: QuerySet[ReturnRequest], *, customer_sends: bool
    ) -> None:
        from returns.services import approve_return_request

        for req in queryset:
            try:
                req = approve_return_request(
                    return_id=req.pk, actor=request.user, customer_sends=customer_sends
                )
            except ValidationError as exc:
                messages.error(request, f"Return #{req.pk}: {'; '.join(exc.messages)}")
                continue
            if customer_sends:
                messages.success(
                    request,
                    f"Return #{req.pk}: approved. The customer gets an email with your address.",
                )
                continue
            messages.success(request, f"Return #{req.pk}: approved, return AWB {req.return_awb}.")
            if warning := getattr(req, "courier_warning", ""):
                messages.warning(request, f"Return #{req.pk}: {warning}")

    @admin.action(description="Inspect and refund / reject", permissions=["manage_finance"])
    def refund_return_action(
        self, request: HttpRequest, queryset: QuerySet[ReturnRequest]
    ) -> HttpResponse | None:
        from payments.services import paid_by_bank
        from returns.services import inspect_and_decide_return, returned_items

        selected = request.POST.getlist(ACTION_CHECKBOX_NAME)
        if len(selected) != 1 or queryset.count() > 1:
            messages.error(request, "Refund one return at a time: select a single return.")
            return None
        # Not from `queryset`: it keeps the list's filters, and a return that was just refunded no
        # longer matches "approved", so a second submit would look like a failure.
        req = self.get_queryset(request).select_related("order").filter(pk=selected[0]).first()
        if req is None:
            messages.error(request, "That return no longer exists.")
            return None
        if req.status == ReturnRequest.STATUS_REFUNDED:
            messages.warning(
                request,
                f"Return #{req.pk} is already refunded (INR {req.refund_amount_inr}). "
                "Nothing more was sent.",
            )
            return None
        if request.POST.get("apply"):
            decision = request.POST.get("decision", "")
            try:
                amount = Decimal(request.POST.get("refund_amount_inr") or "0")
            except InvalidOperation:
                messages.error(request, "Refund amount must be a number, e.g. 100.00.")
                return None
            try:
                req = inspect_and_decide_return(
                    return_id=req.pk,
                    decision=decision,
                    refund_amount_inr=amount,
                    restock_approved=request.POST.get("restock_approved") == "on",
                    notes=(request.POST.get("notes") or "").strip(),
                    actor=request.user,
                    bank_reference=(request.POST.get("bank_reference") or "").strip(),
                )
            except ValidationError as exc:
                messages.error(request, f"Return #{req.pk}: {'; '.join(exc.messages)}")
                return None
            if req.status == ReturnRequest.STATUS_REJECTED:
                messages.success(request, f"Return #{req.pk}: rejected.")
            elif paid_by_bank(req.order_id):
                messages.success(
                    request,
                    f"Return #{req.pk}: bank refund of INR {req.refund_amount_inr} recorded, "
                    "credit note issued.",
                )
            else:
                messages.success(
                    request,
                    f"Return #{req.pk}: refund of INR {req.refund_amount_inr} sent to the payment "
                    "provider. Its status is under Payments > Refunds (pending until the "
                    "provider confirms).",
                )
            return None
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "req": req,
            "items": returned_items(req),
            "paid_by_bank": paid_by_bank(req.order_id),
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
            "title": f"Inspect return #{req.pk} ({req.order.order_number})",
        }
        return TemplateResponse(request, "admin/returns/refund_return.html", context)


@admin.register(WarrantyRegistration)
class WarrantyRegistrationAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("serial_number", "customer_email", "order_id", "variant_id", "warranty_months")
    search_fields = ("serial_number", "customer_email")


@admin.register(WarrantyClaim)
class WarrantyClaimAdmin(StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    view_permissions = ("accounts.manage_support", "accounts.manage_order")
    list_display = (
        "registration",
        "status",
        "shipping_charge_inr",
        "tickets",
        "created_at",
    )
    list_filter = ("status",)
    readonly_fields = ("tickets",)

    def get_queryset(self, request: HttpRequest) -> QuerySet[WarrantyClaim]:
        return super().get_queryset(request).select_related("registration")

    @admin.display(description="Support tickets")
    def tickets(self, obj: WarrantyClaim) -> str:
        """Links to the tickets about this claim (each ticket stores the claim's number)."""
        from django.urls import reverse
        from django.utils.html import format_html_join

        from support.services import tickets_for_warranty_claims

        if obj.pk is None:
            return "-"
        found = tickets_for_warranty_claims([obj.pk]).get(obj.pk, [])
        if not found:
            return "-"
        return format_html_join(
            ", ",
            '<a href="{}">{}</a> ({})',
            (
                (
                    reverse("admin:support_supportticket_change", args=[t.pk]),
                    t.ticket_number,
                    t.get_status_display(),
                )
                for t in found
            ),
        )
    actions = [
        *CSVAdminMixin.actions,
        "approve_warranty_claim_action",
        "reject_warranty_claim_action",
        "complete_warranty_claim_action",
    ]

    @admin.action(description="Approve selected warranty claims", permissions=["manage_support"])
    def approve_warranty_claim_action(
        self, request: HttpRequest, queryset: QuerySet[WarrantyClaim]
    ) -> None:
        from audit.services import record_audit_event

        updated = 0
        with transaction.atomic():
            for claim in queryset.filter(status=WarrantyClaim.STATUS_SUBMITTED):
                claim.status = WarrantyClaim.STATUS_APPROVED
                claim.save(update_fields=["status"])
                record_audit_event(
                    action="approve_warranty_claim",
                    model_name="returns.WarrantyClaim",
                    object_id=str(claim.pk),
                    actor=request.user,
                    new_values={"status": claim.status},
                )
                updated += 1
        messages.success(request, f"Approved {updated} warranty claim(s).")

    @admin.action(description="Reject selected warranty claims", permissions=["manage_support"])
    def reject_warranty_claim_action(
        self, request: HttpRequest, queryset: QuerySet[WarrantyClaim]
    ) -> None:
        from audit.services import record_audit_event

        updated = 0
        with transaction.atomic():
            for claim in queryset.filter(status=WarrantyClaim.STATUS_SUBMITTED):
                claim.status = WarrantyClaim.STATUS_REJECTED
                claim.save(update_fields=["status"])
                record_audit_event(
                    action="reject_warranty_claim",
                    model_name="returns.WarrantyClaim",
                    object_id=str(claim.pk),
                    actor=request.user,
                    new_values={"status": claim.status},
                )
                updated += 1
        messages.success(request, f"Rejected {updated} warranty claim(s).")

    @admin.action(description="Complete approved warranty claims", permissions=["manage_support"])
    def complete_warranty_claim_action(
        self, request: HttpRequest, queryset: QuerySet[WarrantyClaim]
    ) -> None:
        from audit.services import record_audit_event

        updated = 0
        with transaction.atomic():
            for claim in queryset.filter(status=WarrantyClaim.STATUS_APPROVED):
                claim.status = WarrantyClaim.STATUS_RESOLVED
                claim.save(update_fields=["status"])
                record_audit_event(
                    action="complete_warranty_claim",
                    model_name="returns.WarrantyClaim",
                    object_id=str(claim.pk),
                    actor=request.user,
                    new_values={"status": claim.status},
                )
                updated += 1
        messages.success(request, f"Completed {updated} warranty claim(s).")
