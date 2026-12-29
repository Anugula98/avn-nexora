import base64
from typing import Any

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest
from django.utils.html import format_html
from unfold.admin import ModelAdmin
from unfold.widgets import (
    UnfoldAdminCheckboxSelectMultipleWidget,
    UnfoldAdminFileFieldWidget,
    UnfoldAdminRadioSelectWidget,
    UnfoldAdminTextInputWidget,
    UnfoldBooleanWidget,
)

from checkout.models import CheckoutSession, Seller, SellerSignature
from checkout.sellers import (
    AUDITED_FIELDS,
    legal_name_warnings,
    save_seller,
    signature_image,
)
from checkout.signature import fetch_picture, prepare_signature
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
        "Printed on invoices in small print below the company name. The shop shows it only "
        "where you tick it below.",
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
    "complaints_name": (
        "Complaints contact",
        "Name and role of the person who handles complaints. The Seller information page shows it "
        "exactly as written here. Empty: not shown.",
    ),
    "complaints_email": (
        "Email for complaints",
        "Shown on the Seller information page. Empty: not shown.",
    ),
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

    signature_file = forms.FileField(
        label="Upload a signature",
        required=False,
        widget=UnfoldAdminFileFieldWidget(attrs={"accept": "image/png,image/jpeg,image/webp"}),
        help_text="A PNG, JPEG or WebP picture up to 3 MB: dark ink on white paper. Shown on new "
        "invoices and credit notes; those already issued do not change.",
    )
    signature_url = forms.CharField(
        label="Or a link to the picture",
        required=False,
        max_length=1000,
        widget=UnfoldAdminTextInputWidget(attrs={"inputmode": "url", "autocomplete": "off"}),
        help_text="Starts with https:// and opens the picture itself. It is copied once, when "
        "you save.",
    )
    remove_signature = forms.BooleanField(
        label="Remove the signature", required=False, widget=UnfoldBooleanWidget
    )
    new_signature: bytes | None = None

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
        self._read_signature(data)
        return data

    def _read_signature(self, data: dict[str, Any]) -> None:
        upload, url = data.get("signature_file"), (data.get("signature_url") or "").strip()
        if not upload and not url:
            return
        field = "signature_file" if upload else "signature_url"
        if data.get("remove_signature") or (upload and url):
            self.add_error(field, "Choose one: upload a picture, enter a link, or remove it.")
            return
        try:
            self.new_signature = prepare_signature(upload.read() if upload else fetch_picture(url))
        except ValidationError as exc:
            self.add_error(field, exc)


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
                    ("complaints_name", "complaints_email"),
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
                    "signature_preview",
                    ("signature_file", "signature_url"),
                    "remove_signature",
                    "requires_professional_review",
                    "is_default",
                    "updated_at",
                )
            },
        ),
    )

    def get_readonly_fields(self, request: HttpRequest | None, obj: Any = None) -> list[str]:
        return [*super().get_readonly_fields(request, obj), "signature_preview"]

    @admin.display(description="Signature on invoices")
    def signature_preview(self, obj: Seller) -> str:
        image = signature_image(obj.signature_id)
        if image is None:
            return "None"
        return format_html(
            '<img src="data:image/png;base64,{}" alt="Signature" '
            'style="max-height:80px;max-width:260px;background:#fff;padding:6px;">',
            base64.b64encode(image).decode("ascii"),
        )

    @admin.display(description="Company", ordering="trade_name")
    def company(self, obj: Seller) -> str:
        return obj.company_name

    def save_model(self, request: HttpRequest, obj: Seller, form: Any, change: bool) -> None:
        if form.new_signature is not None:
            obj.signature = SellerSignature.objects.create(image=form.new_signature)
        elif form.cleaned_data.get("remove_signature"):
            obj.signature = None
        save_seller(obj, actor=request.user)  # audits the change without the bank details
        for warning in legal_name_warnings({None: [obj.complaints_name]}, seller=obj):
            messages.warning(request, warning)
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
