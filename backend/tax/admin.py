from __future__ import annotations

import json
from typing import Any

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest
from unfold.admin import ModelAdmin

from common.admin_mixins import ActiveToggleMixin, CSVAdminMixin
from common.admin_ops import UnconnectedScreenMixin
from tax.models import (
    HSNCode,
    ProductTaxMapping,
    SACCode,
    TaxCategory,
    TaxJurisdiction,
    TaxRate,
    TaxRule,
    TaxVerificationStatus,
    VariantTaxMapping,
)
from tax.services import verify_tax_object
from tax.tax_csv import import_tax_csv_text


class TaxVerifyMixin:
    @admin.action(description="Verify & activate selected tax records", permissions=["change"])
    def verify_selected(self, request: HttpRequest, queryset: QuerySet[Any]) -> None:
        count = 0
        for obj in queryset:
            verify_tax_object(
                obj, verification_status=TaxVerificationStatus.VERIFIED, actor=request.user
            )
            count += 1
        messages.success(request, f"Verified {count} tax record(s).")

    @admin.action(description="Reject selected tax records", permissions=["change"])
    def reject_selected(self, request: HttpRequest, queryset: QuerySet[Any]) -> None:
        count = 0
        for obj in queryset:
            verify_tax_object(
                obj, verification_status=TaxVerificationStatus.REJECTED, actor=request.user
            )
            count += 1
        messages.success(request, f"Rejected {count} tax record(s).")


@admin.register(TaxCategory)
class TaxCategoryAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("code", "name", "tax_treatment", "is_active", "updated_at")
    list_filter = ("tax_treatment", "is_active")
    search_fields = ("code", "name", "description")
    csv_columns = ["code", "name", "description", "tax_treatment", "is_active"]
    csv_sample_row = [
        "taxable-18",
        "Standard 18% GST",
        "Standard goods/services",
        "taxable",
        "true",
    ]
    csv_filename_prefix = "tax_categories"

    def get_csv_row(self, obj: TaxCategory) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.description,
            obj.tax_treatment,
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_tax_csv_text("categories", csv_text)


@admin.register(TaxRate)
class TaxRateAdmin(TaxVerifyMixin, ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "code",
        "name",
        "tax_category",
        "gst_rate",
        "effective_from",
        "effective_to",
        "verification_status",
        "is_active",
    )
    list_filter = ("verification_status", "is_active", "tax_category")
    search_fields = ("code", "name", "notification_reference")
    actions = [
        "verify_selected",
        "reject_selected",
        "export_selected_csv",
        "export_selected_xlsx",
        "activate_selected",
        "deactivate_selected",
    ]
    csv_columns = [
        "code",
        "name",
        "tax_category_code",
        "gst_rate",
        "cgst_rate",
        "sgst_rate",
        "utgst_rate",
        "igst_rate",
        "cess_rate",
        "effective_from",
        "effective_to",
        "notification_reference",
        "source_url",
        "verification_status",
        "is_active",
    ]
    csv_sample_row = [
        "gst-18",
        "18% GST Slab",
        "taxable-standard",
        "18.00",
        "9.00",
        "9.00",
        "9.00",
        "18.00",
        "0.00",
        "2026-04-01",
        "",
        "Pending CBIC check",
        "",
        "pending",
        "false",
    ]
    csv_filename_prefix = "tax_rates"

    def get_csv_row(self, obj: TaxRate) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.tax_category.code,
            str(obj.gst_rate),
            str(obj.cgst_rate),
            str(obj.sgst_rate),
            str(obj.utgst_rate),
            str(obj.igst_rate),
            str(obj.cess_rate),
            str(obj.effective_from),
            str(obj.effective_to or ""),
            obj.notification_reference,
            obj.source_url,
            obj.verification_status,
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_tax_csv_text("rates", csv_text)


@admin.register(HSNCode)
class HSNCodeAdmin(TaxVerifyMixin, ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "code",
        "tax_category",
        "effective_from",
        "verification_status",
        "is_active",
    )
    list_filter = ("verification_status", "is_active", "tax_category")
    search_fields = ("code", "description", "source_reference")
    actions = ["verify_selected", "reject_selected", "export_selected_csv", "export_selected_xlsx"]
    csv_columns = [
        "code",
        "description",
        "tax_category_code",
        "effective_from",
        "effective_to",
        "source_reference",
        "verification_status",
        "is_active",
    ]
    csv_sample_row = [
        "8477",
        "Machinery for working rubber or plastics",
        "taxable-standard",
        "2026-04-01",
        "",
        "Pending CBIC verification",
        "pending",
        "false",
    ]
    csv_filename_prefix = "hsn_codes"

    def get_csv_row(self, obj: HSNCode) -> list[str]:
        return [
            obj.code,
            obj.description,
            obj.tax_category.code,
            str(obj.effective_from),
            str(obj.effective_to or ""),
            obj.source_reference,
            obj.verification_status,
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_tax_csv_text("hsn", csv_text)


@admin.register(SACCode)
class SACCodeAdmin(TaxVerifyMixin, ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = (
        "code",
        "tax_category",
        "effective_from",
        "verification_status",
        "is_active",
    )
    list_filter = ("verification_status", "is_active", "tax_category")
    search_fields = ("code", "description", "source_reference")
    actions = ["verify_selected", "reject_selected", "export_selected_csv", "export_selected_xlsx"]
    csv_columns = HSNCodeAdmin.csv_columns
    csv_sample_row = [
        "998912",
        "3D printing & manufacturing services",
        "taxable-standard",
        "2026-04-01",
        "",
        "Pending CBIC verification",
        "pending",
        "false",
    ]
    csv_filename_prefix = "sac_codes"

    def get_csv_row(self, obj: SACCode) -> list[str]:
        return [
            obj.code,
            obj.description,
            obj.tax_category.code,
            str(obj.effective_from),
            str(obj.effective_to or ""),
            obj.source_reference,
            obj.verification_status,
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_tax_csv_text("sac", csv_text)


@admin.register(ProductTaxMapping)
class ProductTaxMappingAdmin(
    UnconnectedScreenMixin, TaxVerifyMixin, ActiveToggleMixin, CSVAdminMixin, ModelAdmin
):
    list_display = (
        "product",
        "hsn_code",
        "sac_code",
        "tax_category",
        "price_includes_tax",
        "effective_from",
        "verification_status",
        "is_active",
    )
    list_filter = ("verification_status", "is_active", "price_includes_tax", "tax_category")
    search_fields = ("product__name", "product__slug", "hsn_code__code", "sac_code__code")
    autocomplete_fields = ("product", "hsn_code", "sac_code")
    actions = ["verify_selected", "reject_selected", "export_selected_csv", "export_selected_xlsx"]
    csv_columns = [
        "product_slug",
        "hsn_code",
        "sac_code",
        "tax_category_code",
        "price_includes_tax",
        "effective_from",
        "effective_to",
        "verification_status",
        "is_active",
    ]
    csv_sample_row = [
        "bambu-lab-a1",
        "8477",
        "",
        "taxable-standard",
        "true",
        "2026-04-01",
        "",
        "pending",
        "false",
    ]
    csv_filename_prefix = "product_tax_mappings"

    def get_csv_row(self, obj: ProductTaxMapping) -> list[str]:
        return [
            obj.product.slug,
            obj.hsn_code.code if obj.hsn_code else "",
            obj.sac_code.code if obj.sac_code else "",
            obj.tax_category.code,
            str(obj.price_includes_tax).lower(),
            str(obj.effective_from),
            str(obj.effective_to or ""),
            obj.verification_status,
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_tax_csv_text("product_mappings", csv_text)


@admin.register(VariantTaxMapping)
class VariantTaxMappingAdmin(
    UnconnectedScreenMixin, TaxVerifyMixin, ActiveToggleMixin, CSVAdminMixin, ModelAdmin
):
    list_display = (
        "variant",
        "hsn_code",
        "sac_code",
        "tax_category",
        "price_includes_tax",
        "effective_from",
        "verification_status",
        "is_active",
    )
    list_filter = ("verification_status", "is_active", "price_includes_tax", "tax_category")
    search_fields = ("variant__sku", "hsn_code__code", "sac_code__code")
    autocomplete_fields = ("variant", "hsn_code", "sac_code")
    actions = ["verify_selected", "reject_selected", "export_selected_csv", "export_selected_xlsx"]
    csv_columns = [
        "variant_sku",
        "hsn_code",
        "sac_code",
        "tax_category_code",
        "price_includes_tax",
        "effective_from",
        "effective_to",
        "verification_status",
        "is_active",
    ]
    csv_sample_row = [
        "AVN-PLAP-001",
        "3916",
        "",
        "taxable-standard",
        "true",
        "2026-04-01",
        "",
        "pending",
        "false",
    ]
    csv_filename_prefix = "variant_tax_mappings"

    def get_csv_row(self, obj: VariantTaxMapping) -> list[str]:
        return [
            obj.variant.sku,
            obj.hsn_code.code if obj.hsn_code else "",
            obj.sac_code.code if obj.sac_code else "",
            obj.tax_category.code,
            str(obj.price_includes_tax).lower(),
            str(obj.effective_from),
            str(obj.effective_to or ""),
            obj.verification_status,
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_tax_csv_text("variant_mappings", csv_text)


@admin.register(TaxJurisdiction)
class TaxJurisdictionAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("state_code", "state_name", "country_code", "jurisdiction_type", "is_active")
    list_filter = ("jurisdiction_type", "is_active")
    search_fields = ("state_code", "state_name")
    csv_columns = ["country_code", "state_code", "state_name", "jurisdiction_type", "is_active"]
    csv_sample_row = ["IN", "29", "Karnataka", "state", "true"]
    csv_filename_prefix = "tax_jurisdictions"

    def get_csv_row(self, obj: TaxJurisdiction) -> list[str]:
        return [
            obj.country_code,
            obj.state_code,
            obj.state_name,
            obj.jurisdiction_type,
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_tax_csv_text("jurisdictions", csv_text)


@admin.register(TaxRule)
class TaxRuleAdmin(ActiveToggleMixin, CSVAdminMixin, ModelAdmin):
    list_display = ("code", "name", "priority", "tax_treatment", "effective_from", "is_active")
    list_filter = ("tax_treatment", "is_active")
    search_fields = ("code", "name", "description")
    csv_columns = [
        "code",
        "name",
        "description",
        "priority",
        "conditions",
        "tax_treatment",
        "effective_from",
        "effective_to",
        "is_active",
    ]
    csv_sample_row = [
        "export-zero-rated",
        "Export Zero-Rated",
        "Zero-rated supply outside India",
        "10",
        '{"country_code": "NEQ:IN"}',
        "zero_rated",
        "2026-04-01",
        "",
        "true",
    ]
    csv_filename_prefix = "tax_rules"

    def get_csv_row(self, obj: TaxRule) -> list[str]:
        return [
            obj.code,
            obj.name,
            obj.description,
            str(obj.priority),
            json.dumps(obj.conditions),
            obj.tax_treatment,
            str(obj.effective_from),
            str(obj.effective_to or ""),
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        return import_tax_csv_text("rules", csv_text)
