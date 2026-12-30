"""Set up what the law asks of the shop itself, and list what only the owner can finish."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from audit.services import record_audit_event
from catalog.models import Product, ProductVariant
from checkout.models import SHOP_NAME, Seller, is_sample_gstin
from checkout.sellers import get_default_seller
from editorial.models import PolicyPage
from editorial.policy_texts import POLICY_TEXTS
from labels.starters import ensure_starter_templates

#: Where the E-Commerce Rules want the seller's legal name. Emails and Google stay as they are.
LEGAL_PLACES = (
    Seller.PLACE_PRODUCTS,
    Seller.PLACE_POLICIES,
    Seller.PLACE_FOOTER,
    Seller.PLACE_SELLER,
    Seller.PLACE_ORDERS,
)
#: HSN chapter headings that fit what the shop sells.
HSN_BY_TYPE = {"filament": "3916", "printed_product": "3926"}
#: Words that make a decoration a toy, which needs a BIS licence.
TOY_WORDS = re.compile(r"\b(toys?|kids?|child(ren)?|baby|babies|young|playset)\b", re.IGNORECASE)
TEXT_FIELDS = ("name", "short_description", "description", "key_features", "meta_description")


def price_with_gst(variant: ProductVariant) -> Decimal:
    full = variant.price_inr * (100 + variant.gst_rate) / 100
    return full.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class Command(BaseCommand):
    help = (
        "Shows the legal name where the law wants it, sets the contact for complaints, adds the "
        "label with all legal details, saves the policy texts as drafts and lists what is still "
        "open. Safe to run again."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--complaints-name", default="", help="Who handles complaints")
        parser.add_argument("--complaints-email", default="", help="Where complaints arrive")
        parser.add_argument(
            "--fill-mrp",
            action="store_true",
            help="Give products without an MRP their price with GST as MRP",
        )
        parser.add_argument(
            "--check", action="store_true", help="Only list what is open; change nothing"
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if options["check"]:
            seller = Seller.objects.filter(is_default=True).first() or Seller()
        else:
            seller = self._set_up(options)
        todo = self._open_points(seller)
        if not todo:
            self.stdout.write(self.style.SUCCESS("Nothing open that this command can see."))
            return
        self.stdout.write(self.style.WARNING(f"Still open ({len(todo)}):"))
        for point in todo:
            self.stdout.write(f"  - {point}")

    def _set_up(self, options: dict[str, Any]) -> Seller:
        seller = self._seller(options["complaints_name"], options["complaints_email"])
        if options["fill_mrp"]:
            self._fill_mrp()
        created = ensure_starter_templates()
        self.stdout.write(f"Label templates added: {', '.join(created) or 'none'}")
        # Drafts that staff already changed stay: only missing texts are prepared.
        call_command("prepare_policies", only_missing=True, stdout=self.stdout)
        return seller

    @transaction.atomic
    def _seller(self, name: str, email: str) -> Seller:
        seller = Seller.objects.select_for_update().get(pk=get_default_seller().pk)
        fields = ("legal_name_places", "complaints_name", "complaints_email")
        old = {field: getattr(seller, field) for field in fields}
        extra = [place for place in LEGAL_PLACES if place not in seller.legal_name_places]
        seller.legal_name_places = [*seller.legal_name_places, *extra]
        seller.complaints_name = name.strip() or seller.complaints_name
        seller.complaints_email = email.strip() or seller.complaints_email
        new = {field: getattr(seller, field) for field in fields}
        if new == old:
            self.stdout.write("Seller: nothing to change")
            return seller
        try:
            seller.clean_fields(exclude=[f.name for f in Seller._meta.fields if f.name not in new])
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc
        seller.save(update_fields=list(fields))
        record_audit_event(
            action="seller.prepared_for_launch",
            model_name="Seller",
            object_id=str(seller.pk),
            old_values=old,
            new_values=new,
        )
        self.stdout.write("Seller: legal name and contact for complaints saved")
        return seller

    @transaction.atomic
    def _fill_mrp(self) -> None:
        count = 0
        for variant in ProductVariant.objects.filter(mrp_inr=None, price_inr__gt=0):
            variant.mrp_inr = price_with_gst(variant)
            variant.save(update_fields=["mrp_inr"])
            count += 1
            record_audit_event(
                action="variant.mrp_filled",
                model_name="ProductVariant",
                object_id=str(variant.pk),
                old_values={"mrp_inr": None},
                new_values={"mrp_inr": str(variant.mrp_inr)},
            )
        self.stdout.write(f"MRP filled in for {count} variant(s)")

    def _open_points(self, seller: Seller) -> list[str]:
        return [*self._open_seller(seller), *self._open_policies(), *self._open_products()]

    def _open_seller(self, seller: Seller) -> list[str]:
        todo = []
        if not seller.gstin:
            todo.append("Seller: enter the GSTIN")
        elif is_sample_gstin(seller.gstin):
            todo.append("Seller: replace the made-up GSTIN with the real one")
        if seller.legal_name.strip().casefold() in ("", SHOP_NAME.casefold()):
            todo.append(
                "Seller: the legal name is still the shop name; for a proprietor it is the "
                "name on the PAN"
            )
        missing = [place for place in LEGAL_PLACES if place not in seller.legal_name_places]
        if missing:
            todo.append(f"Seller: show the legal name also at: {', '.join(missing)}")
        for field, text in (
            ("address", "address"),
            ("contact_phone", "phone number"),
            ("contact_email", "email address"),
            ("complaints_name", "name of the contact for complaints (--complaints-name)"),
            ("complaints_email", "email for complaints (--complaints-email)"),
        ):
            if not getattr(seller, field).strip():
                todo.append(f"Seller: enter the {text}")
        return todo

    def _open_policies(self) -> list[str]:
        todo = []
        live = {p.slug: p for p in PolicyPage.objects.filter(slug__in=POLICY_TEXTS, live=True)}
        for slug, (title, _) in POLICY_TEXTS.items():
            page = live.get(slug)
            if page is None or page.has_unpublished_changes:
                todo.append(f"Policies: read and publish the draft of {title}")
            elif slug == "fair-shopping" and "[" in page.policy_text:
                todo.append(f"Policies: {title} is live but still has blanks in brackets")
        return todo

    def _open_products(self) -> list[str]:
        todo = []
        active = ProductVariant.objects.filter(is_active=True, product__is_active=True)
        variants = list(active.select_related("product"))
        groups = {
            "no MRP, so no legal label can be printed (--fill-mrp)": [
                v.sku for v in variants if v.mrp_inr is None
            ],
            "the MRP is below the price with GST": [
                v.sku for v in variants if v.mrp_inr is not None and v.mrp_inr < price_with_gst(v)
            ],
            "the HSN code does not fit the kind of product": [
                v.sku
                for v in variants
                if not v.hsn_code.startswith(HSN_BY_TYPE.get(v.product.product_type, ""))
            ],
            "the text sounds like a toy, which needs a BIS licence": [
                product.slug
                for product in Product.objects.filter(is_active=True)
                if TOY_WORDS.search(" ".join(str(getattr(product, f)) for f in TEXT_FIELDS))
            ],
        }
        for text, names in groups.items():
            if names:
                more = f" and {len(names) - 5} more" if len(names) > 5 else ""
                todo.append(f"Products: {text}: {', '.join(names[:5])}{more}")
        return todo
