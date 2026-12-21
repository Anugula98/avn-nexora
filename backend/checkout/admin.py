from typing import Any

from django import forms
from django.contrib import admin, messages
from django.http import HttpRequest
from unfold.admin import ModelAdmin
from unfold.widgets import UnfoldAdminRadioSelectWidget

from checkout.models import CheckoutSession, Seller
from checkout.sellers import AUDITED_FIELDS, save_seller
from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, StaffRBACMixin

REGISTERED, NOT_REGISTERED = "gstin", "pan"


class SellerForm(forms.ModelForm):
    """The seller is registered for GST (GSTIN required) or not (PAN required, no GST charged)."""

    tax_registration = forms.ChoiceField(
        label="GST registration",
        choices=[
            (REGISTERED, "Registered for GST: enter the GSTIN. GST is added to new orders."),
            (NOT_REGISTERED, "Not registered: enter the PAN. New orders are sold without GST."),
        ],
        widget=UnfoldAdminRadioSelectWidget,
        help_text="Changing this changes the prices of new orders only: orders already placed "
        "keep their tax.",
    )

    class Meta:
        model = Seller
        fields = "__all__"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        registered = bool(self.instance.gstin)
        self.fields["tax_registration"].initial = REGISTERED if registered else NOT_REGISTERED
        if "gstin" in self.fields:  # read-only for staff without the finance right
            self.fields["gstin"].label = "GSTIN"
            self.fields["gstin"].help_text = "Needed when registered. Cleared when not registered."
        if "pan" in self.fields:
            self.fields["pan"].label = "PAN"
            self.fields[
                "pan"
            ].help_text = "Needed when not registered. Left empty, it is filled in from the GSTIN."

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        choice = data.get("tax_registration")
        if choice == REGISTERED and not (data.get("gstin") or "").strip():
            self.add_error("gstin", "Enter the GSTIN, or choose Not registered.")
        elif choice == NOT_REGISTERED:
            # A GSTIN left in the field would keep GST switched on. An empty PAN is refused by
            # Seller.clean, which runs next.
            data["gstin"] = ""
        return data


@admin.register(Seller)
class SellerAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    """Edit the legal seller. Adding, deleting and importing stay off: one seller for now."""

    form = SellerForm
    view_permissions = ("accounts.manage_finance",)
    editable_fields = AUDITED_FIELDS
    list_display = ("legal_name", "gstin", "pan", "state_name", "state_code", "is_default")
    search_fields = ("legal_name", "gstin")
    fieldsets = (
        ("Tax registration", {"fields": ("tax_registration", "gstin", "pan")}),
        ("Seller", {"fields": ("legal_name", "trade_name", "address", "state_name", "state_code")}),
        (
            "Invoices",
            {
                "fields": (
                    "invoice_prefix",
                    "credit_note_prefix",
                    "invoice_footer",
                    "bank_details",
                    "requires_professional_review",
                    "is_default",
                    "updated_at",
                )
            },
        ),
    )

    def save_model(self, request: HttpRequest, obj: Seller, form: Any, change: bool) -> None:
        save_seller(obj, actor=request.user)  # audits the change without the bank details
        was_registered = bool(form.initial.get("gstin"))
        if was_registered != bool(obj.gstin):
            messages.warning(
                request,
                "GST is now added to new orders."
                if obj.gstin
                else "New orders are now sold without GST.",
            )


@admin.register(CheckoutSession)
class CheckoutSessionAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("session_token", "cart_id", "user_id", "customer_email", "pin_code")
    search_fields = ("session_token", "customer_email", "pin_code")
