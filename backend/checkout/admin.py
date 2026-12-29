from typing import Any

from django import forms
from django.contrib import admin, messages
from django.http import HttpRequest
from unfold.admin import ModelAdmin
from unfold.widgets import (
    UnfoldAdminCheckboxSelectMultipleWidget,
    UnfoldAdminRadioSelectWidget,
    UnfoldAdminTextInputWidget,
)

from checkout.models import CheckoutSession, Seller
from checkout.sellers import AUDITED_FIELDS, save_seller
from common.admin_mixins import CSVAdminMixin
from common.admin_ops import LockedRecordsMixin, StaffRBACMixin

REGISTERED, NOT_REGISTERED = "gstin", "pan"


#: Label and help text on the form: company names instead of database names.
FIELD_TEXTS = {
    "trade_name": (
        "Company name",
        "Shown to customers: shop pages, orders, policies, emails and shipping labels.",
    ),
    "legal_name": (
        "Legal name",
        "The registered owner, as on the PAN. A sole proprietor enters their own name. "
        "Printed on invoices next to the company name. The shop shows it only where you "
        "tick it below.",
    ),
    "legal_name_places": (
        "Show the legal name in",
        "Nothing ticked: customers see the company name everywhere, also where a product or "
        "policy text holds the legal name exactly as written above. Invoices and refund receipts "
        "always carry it. The law may ask for it on the shop: ask your lawyer.",
    ),
    "order_alert_emails": (
        "New order alerts to",
        "Gets an email for every new order. Several addresses: put a comma between them. "
        "Empty: the email above.",
    ),
    "contact_email": ("Email", "Shown on the shop and in the policies."),
    "contact_phone": ("Mobile number", "Shown on the shop, for example +91 98765 43210."),
    "address": ("Address", "The full address with PIN code. Shown on the shop and on invoices."),
    "city": ("City", ""),
    "support_hours": ("Support hours", "For example Mon-Sat, 9:30 AM - 6:30 PM."),
    "bank_ifsc": ("IFSC code", "11 characters, on the cheque book or passbook."),
    "bank_name": ("Bank name", ""),
    "bank_city": ("City", ""),
    "bank_branch": ("Branch name", ""),
    "bank_account_name": ("Company name (as per bank details)", "Exactly as the bank has it."),
    "bank_account_number": ("Bank account number", ""),
    "bank_account_type": ("Account type", ""),
    "bank_effective_date": ("Effective date", "The day from which this account is used."),
}


class SellerForm(forms.ModelForm):
    """The seller is registered for GST (GSTIN required) or not (PAN required, no GST charged)."""

    tax_registration = forms.ChoiceField(
        label="GST registration",
        choices=[
            (REGISTERED, "Registered for GST: enter the GSTIN"),
            (NOT_REGISTERED, "Not registered: enter the PAN"),
        ],
        widget=UnfoldAdminRadioSelectWidget,
        help_text="Registered: GST is added to new orders. Not registered: they are sold without "
        "GST. Changing this changes the prices of new orders only: orders already placed "
        "keep their tax.",
    )

    legal_name_places = forms.MultipleChoiceField(
        choices=Seller.LEGAL_NAME_PLACES,
        required=False,
        widget=UnfoldAdminCheckboxSelectMultipleWidget,
    )

    confirm_account_number = forms.CharField(
        label="Confirm account number",
        required=False,
        max_length=18,
        widget=UnfoldAdminTextInputWidget(attrs={"autocomplete": "off", "inputmode": "numeric"}),
        help_text="Type it again when you enter or change the account number.",
    )

    class Meta:
        model = Seller
        fields = "__all__"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for name, (label, text) in FIELD_TEXTS.items():
            if name in self.fields:
                self.fields[name].label = label
                self.fields[name].help_text = text
        if "trade_name" in self.fields:
            self.fields["trade_name"].required = True
            if not self.instance.trade_name:
                self.initial = {**self.initial, "trade_name": self.instance.legal_name}
        if "bank_account_number" in self.fields:
            self.fields["bank_account_number"].widget.attrs.update(
                {"autocomplete": "off", "inputmode": "numeric"}
            )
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

    def clean_bank_ifsc(self) -> str:
        return str(self.cleaned_data["bank_ifsc"] or "").strip().upper()

    def clean_pan(self) -> str:
        return str(self.cleaned_data["pan"] or "").strip().upper()

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        choice = data.get("tax_registration")
        if choice == REGISTERED and not (data.get("gstin") or "").strip():
            self.add_error("gstin", "Enter the GSTIN, or choose Not registered.")
        elif choice == NOT_REGISTERED:
            # A GSTIN left in the field would keep GST switched on. An empty PAN is refused by
            # Seller.clean, which runs next.
            data["gstin"] = ""
        number = data.get("bank_account_number") or ""
        confirmed = data.get("confirm_account_number") or ""
        if "bank_account_number" in self.changed_data and "bank_account_number" in data:
            if number != confirmed:
                self.add_error("confirm_account_number", "The two account numbers do not match.")
        return data


@admin.register(Seller)
class SellerAdmin(LockedRecordsMixin, StaffRBACMixin, CSVAdminMixin, ModelAdmin):
    """Edit the legal seller. Adding, deleting and importing stay off: one seller for now."""

    form = SellerForm
    view_permissions = ("accounts.manage_finance",)
    editable_fields = AUDITED_FIELDS
    list_display = ("company", "legal_name", "gstin", "pan", "state_name", "is_default")
    search_fields = ("legal_name", "trade_name", "gstin")
    fieldsets = (
        (
            "Company",
            {
                "description": "The shop, the policies and the emails read these details. "
                "A change shows on the shop within a minute.",
                "fields": (
                    ("trade_name", "legal_name"),
                    "legal_name_places",
                    ("contact_email", "contact_phone"),
                    "order_alert_emails",
                    "address",
                    ("city", "support_hours"),
                    ("state_name", "state_code"),
                ),
            },
        ),
        ("Tax registration", {"fields": ("tax_registration", ("gstin", "pan"))}),
        (
            "Bank information",
            {
                "description": "Never shown to customers.",
                "fields": (("bank_ifsc", "bank_name"), ("bank_city", "bank_branch")),
            },
        ),
        (
            "Account information",
            {
                "fields": (
                    "bank_account_name",
                    ("bank_account_number", "confirm_account_number"),
                    ("bank_account_type", "bank_effective_date"),
                )
            },
        ),
        (
            "Invoices",
            {
                "fields": (
                    "invoice_prefix",
                    "credit_note_prefix",
                    "invoice_footer",
                    "requires_professional_review",
                    "is_default",
                    "updated_at",
                )
            },
        ),
    )

    @admin.display(description="Company", ordering="trade_name")
    def company(self, obj: Seller) -> str:
        return obj.company_name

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
