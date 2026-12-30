from __future__ import annotations

import re
import secrets
from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator, validate_email
from django.db import models
from django.db.models import F, Q

from common.db_constraints import non_negative
from tax.states import GST_STATES, state_key

GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
#: The fourth letter of a PAN: person, company, firm, trust, association and so on.
PAN_HOLDER_TYPES = tuple("ABCFGHJLPT")
_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_check_digit_ok(gstin: str) -> bool:
    """Whether the last character of a well-formed GSTIN matches the other fourteen.

    The same check as ``tax.services`` uses for buyers' GSTINs; it catches most typing mistakes.
    """
    factor, total = 2, 0
    for char in reversed(gstin[:-1]):
        product = _GSTIN_CHARS.index(char) * factor
        total += product // 36 + product % 36
        factor = 1 if factor == 2 else 2
    return gstin[-1] == _GSTIN_CHARS[(36 - total % 36) % 36]


def is_sample_gstin(gstin: str) -> bool:
    """A made-up GSTIN for trying out the shop, such as 29XXXXX0000X1Z4.

    It passes the check digit, but no PAN has such a holder type (its fourth letter) or 0000.
    """
    return bool(gstin) and (gstin[5:6] not in PAN_HOLDER_TYPES or gstin[7:11] == "0000")


def generate_session_token() -> str:
    return secrets.token_urlsafe(24)


PHONE_VALIDATOR = RegexValidator(
    r"^\+?[0-9](?:[ -]?[0-9]){7,14}$", "Enter a phone number such as +91 98765 43210."
)


def validate_email_list(value: str) -> None:
    """Email addresses with commas between them."""
    for part in value.split(","):
        try:
            validate_email(part.strip())
        except ValidationError as exc:
            raise ValidationError(
                f"\"{part.strip()}\" is not an email address. Put a comma between two addresses."
            ) from exc


#: What customers read while the seller has no company name.
SHOP_NAME = "AVN Nexora"


def validate_legal_name_places(value: Any) -> None:
    known = {place for place, _ in Seller.LEGAL_NAME_PLACES}
    if not isinstance(value, list) or any(place not in known for place in value):
        raise ValidationError("Choose places from the list.")


class SellerSignature(models.Model):
    """A signature for invoices, as a PNG. Never changed or deleted: issued invoices show it."""

    image = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Signature {self.pk}"


class Seller(models.Model):
    """A legal entity that sells: its details go on invoices and decide the GST split.

    One seller today. Every order and invoice points at it, so a second legal entity can be added
    later without touching old records.
    """

    ACCOUNT_CURRENT = "current"
    ACCOUNT_SAVINGS = "savings"
    ACCOUNT_OVERDRAFT = "overdraft"
    ACCOUNT_TYPES = [
        (ACCOUNT_CURRENT, "Current account"),
        (ACCOUNT_SAVINGS, "Savings account"),
        (ACCOUNT_OVERDRAFT, "Overdraft or cash credit"),
    ]

    # Where customers may read the legal name. Invoices are not in the list: they always carry it.
    PLACE_PRODUCTS = "products"
    PLACE_POLICIES = "policies"
    PLACE_FOOTER = "footer"
    PLACE_ABOUT = "about"
    PLACE_ORDERS = "orders"
    PLACE_EMAILS = "emails"
    PLACE_SELLER = "seller"
    PLACE_SEARCH = "search"
    LEGAL_NAME_PLACES = [
        (PLACE_PRODUCTS, "Product pages (manufacturer and packer)"),
        (PLACE_POLICIES, "Policy pages"),
        (PLACE_FOOTER, "Footer of every page"),
        (PLACE_ABOUT, "About and contact page"),
        (PLACE_SELLER, "Seller information page"),
        (PLACE_ORDERS, "Order and invoice pages"),
        (PLACE_EMAILS, "Emails to customers"),
        (PLACE_SEARCH, "Details for Google (not visible on the page)"),
    ]

    legal_name = models.CharField(max_length=200, default="AVN Nexora")
    legal_name_places = models.JSONField(
        default=list,
        blank=True,
        validators=[validate_legal_name_places],
        help_text="Where customers may read the legal name. Empty: nowhere but on invoices.",
    )
    trade_name = models.CharField(max_length=200, blank=True, default="")
    gstin = models.CharField(
        max_length=15,
        blank=True,
        default="",
        help_text="Leave empty while not registered for GST: the shop then charges no GST.",
    )
    pan = models.CharField(
        max_length=10,
        blank=True,
        default="",
        validators=[RegexValidator(r"^[A-Z]{5}[0-9]{4}[A-Z]$", "Enter a PAN such as ABCDE1234F.")],
    )
    state_name = models.CharField(max_length=100, default="Karnataka")
    state_code = models.CharField(
        max_length=4, default="29", help_text="Two-digit GST state code. Decides CGST/SGST or IGST."
    )
    address = models.TextField(blank=True, default="")
    city = models.CharField(max_length=120, blank=True, default="")
    contact_email = models.EmailField(blank=True, default="")
    order_alert_emails = models.CharField(
        max_length=500, blank=True, default="", validators=[validate_email_list]
    )
    contact_phone = models.CharField(
        max_length=20,
        blank=True,
        default="",
        validators=[PHONE_VALIDATOR],
    )
    support_hours = models.CharField(max_length=120, blank=True, default="")
    # db_default: the version before this one adds a seller without them.
    complaints_name = models.CharField(max_length=160, blank=True, default="", db_default="")
    complaints_email = models.EmailField(blank=True, default="", db_default="")
    bank_ifsc = models.CharField(
        max_length=11,
        blank=True,
        default="",
        validators=[
            RegexValidator(r"^[A-Z]{4}0[A-Z0-9]{6}$", "Enter an IFSC such as ABCD0123456.")
        ],
    )
    bank_name = models.CharField(max_length=120, blank=True, default="")
    bank_city = models.CharField(max_length=120, blank=True, default="")
    bank_branch = models.CharField(max_length=120, blank=True, default="")
    bank_account_name = models.CharField(max_length=200, blank=True, default="")
    bank_account_number = models.CharField(
        max_length=18,
        blank=True,
        default="",
        validators=[RegexValidator(r"^[0-9]{9,18}$", "Enter the 9 to 18 digits only.")],
    )
    bank_account_type = models.CharField(
        max_length=10, blank=True, default="", choices=ACCOUNT_TYPES
    )
    bank_effective_date = models.DateField(null=True, blank=True)
    bank_details = models.TextField(
        blank=True, default="", help_text="Written from the bank fields when they are filled in."
    )
    invoice_prefix = models.CharField(
        max_length=3,  # INV/26-27/000001 is 16 characters, the most a GST invoice number may have
        unique=True,
        default="INV",
        help_text="Up to 3 characters. Used from the next financial year: a year that has started "
        "keeps its series.",
    )
    credit_note_prefix = models.CharField(
        max_length=3, unique=True, default="CN", help_text="As for the invoice prefix."
    )
    invoice_footer = models.CharField(
        max_length=255,
        blank=True,
        default="Subject to Bengaluru jurisdiction.",
    )
    signature = models.ForeignKey(
        SellerSignature,
        null=True,
        blank=True,
        editable=False,  # the form uploads one
        on_delete=models.PROTECT,
        related_name="+",
    )
    requires_professional_review = models.BooleanField(default=True)
    is_default = models.BooleanField(
        default=False, editable=False, help_text="The seller used for new orders."
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["is_default"], condition=Q(is_default=True), name="seller_one_default"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.legal_name} ({self.state_name})"

    def clean(self) -> None:
        """Refuse tax details that are missing or contradict each other.

        The seller needs a GSTIN (registered: GST is charged) or at least a PAN (not registered).
        A GSTIN holds the PAN in characters 3 to 12, so an empty PAN is filled in from it.
        """
        errors = {}
        self.gstin = (self.gstin or "").strip().upper()
        self.pan = (self.pan or "").strip().upper()
        if self.gstin and not GSTIN_PATTERN.match(self.gstin):
            errors["gstin"] = "Enter a 15-character GSTIN such as 29ABCDE1234F1Z5."
        elif self.gstin and not gstin_check_digit_ok(self.gstin):
            errors["gstin"] = "The last character does not match: check the GSTIN for a typo."
        elif self.gstin and not self.pan:
            self.pan = self.gstin[2:12]
        if not self.gstin and not self.pan:
            errors["pan"] = "Enter the PAN, or the GSTIN if registered for GST."
        expected = GST_STATES.get(self.state_code)
        if expected is None:
            errors["state_code"] = "Unknown GST state code."
        elif state_key(self.state_name) != state_key(self.state_code):
            errors["state_code"] = f"State code {self.state_code} is {expected}."
        if not self.gstin or "gstin" in errors:
            pass
        elif not self.gstin.startswith(self.state_code):
            errors["gstin"] = "The GSTIN belongs to another state than the state code."
        elif self.gstin[2:12] != self.pan:
            errors["pan"] = "The PAN does not match the one inside the GSTIN."
        errors.update(self._bank_errors())
        if errors:
            raise ValidationError(errors)

    def _bank_errors(self) -> dict[str, str]:
        """Bank details are complete or empty: half an account cannot be paid into."""
        self.bank_ifsc = (self.bank_ifsc or "").strip().upper()
        needed = {
            "bank_ifsc": "Enter the IFSC.",
            "bank_name": "Enter the bank name.",
            "bank_account_name": "Enter the name on the account.",
            "bank_account_number": "Enter the account number.",
        }
        others = ("bank_city", "bank_branch", "bank_account_type", "bank_effective_date")
        if not any(getattr(self, name) for name in (*needed, *others)):
            return {}
        return {name: text for name, text in needed.items() if not getattr(self, name)}

    @property
    def company_name(self) -> str:
        """The name customers see. Never the legal name, which has its own setting."""
        return self.trade_name.strip() or SHOP_NAME

    def shows_legal_name(self, place: str) -> bool:
        return place in self.legal_name_places

    def _bank_text(self) -> str:
        lines = [
            ("Account name", self.bank_account_name),
            ("Account number", self.bank_account_number),
            ("Account type", dict(self.ACCOUNT_TYPES).get(self.bank_account_type, "")),
            ("IFSC", self.bank_ifsc),
            ("Bank", self.bank_name),
            ("Branch", ", ".join(v for v in (self.bank_branch, self.bank_city) if v)),
        ]
        return "\n".join(f"{label}: {value}" for label, value in lines if value)

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.bank_account_number:
            self.bank_details = self._bank_text()
        # There is always a default: the first seller becomes it, and the only one stays it.
        if not self.is_default:
            others = Seller.objects.filter(is_default=True).exclude(pk=self.pk)
            self.is_default = not others.exists()
        super().save(*args, **kwargs)


class CheckoutSession(models.Model):
    STATUS_OPEN = "open"
    STATUS_CONFIRMED = "confirmed"

    STATUS_CHOICES = [
        (STATUS_OPEN, "Open"),
        (STATUS_CONFIRMED, "Confirmed"),
    ]

    session_token = models.CharField(
        max_length=64, unique=True, default=generate_session_token, db_index=True
    )
    cart_id = models.PositiveBigIntegerField(db_index=True)
    user_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    customer_email = models.EmailField()
    address_json = models.JSONField(default=dict)
    pin_code = models.CharField(max_length=6)
    coupon_code = models.CharField(max_length=40, blank=True, default="")
    subtotal_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    cgst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    sgst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    igst_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    shipping_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_inr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    estimated_days = models.PositiveIntegerField(default=5)
    price_snapshot = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_OPEN)
    confirmed_order = models.ForeignKey(
        "orders.Order", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            *non_negative(
                "chk",
                "subtotal_inr",
                "discount_inr",
                "cgst_inr",
                "sgst_inr",
                "igst_inr",
                "tax_inr",
                "shipping_inr",
                "total_inr",
            ),
            models.CheckConstraint(
                condition=Q(tax_inr=F("cgst_inr") + F("sgst_inr") + F("igst_inr")),
                name="chk_tax_equals_gst_split",
            ),
            models.CheckConstraint(
                condition=Q(
                    total_inr=F("subtotal_inr")
                    - F("discount_inr")
                    + F("tax_inr")
                    + F("shipping_inr")
                ),
                name="chk_total_matches_components",
            ),
        ]
