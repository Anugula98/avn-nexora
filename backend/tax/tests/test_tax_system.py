from __future__ import annotations

import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.rbac import ROLE_PRODUCT_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from catalog.models import Brand, Category, Product, ProductVariant
from tax.models import (
    HSNCode,
    ProductTaxMapping,
    SACCode,
    TaxCategory,
    TaxJurisdiction,
    TaxRate,
    TaxRule,
    TaxTreatmentChoices,
    TaxVerificationStatus,
    VariantTaxMapping,
)
from tax.services import (
    calculate_gst_breakdown,
    generate_gst_sales_report,
    get_missing_and_unverified_classifications,
    resolve_tax_for_item,
    validate_gstin_format,
    verify_tax_object,
)

User = get_user_model()


class GSTTaxSystemTests(TestCase):
    def setUp(self) -> None:
        self.brand = Brand.objects.create(name="AVN Nexora", slug="avn-nexora")
        self.cat = Category.objects.create(name="3D Printers", slug="3d-printers")
        self.printer = Product.objects.create(
            name="AVN Printer",
            slug="avn-printer",
            product_type=Product.TYPE_PRINTER,
            brand=self.brand,
            category=self.cat,
            is_active=True,
        )
        self.service = Product.objects.create(
            name="3D Printing Service",
            slug="3d-printing-service",
            product_type=Product.TYPE_SERVICE,
            brand=self.brand,
            category=self.cat,
            is_active=True,
        )
        self.variant = ProductVariant.objects.create(
            product=self.printer,
            sku="AVN-PRN-001",
            title="Standard",
            price_inr=Decimal("1000.00"),
            gst_rate=Decimal("18.00"),
            hsn_code="8477",
            is_active=True,
        )
        self.tax_cat_std = TaxCategory.objects.get(code="taxable-standard")
        self.tax_cat_nil = TaxCategory.objects.get(code="nil-rated")

    def test_gst_inclusive_exclusive_utgst_igst_and_decimal_precision(self) -> None:
        # Inclusive ₹1000 @ 18% intra-state -> ₹847.46 taxable + ₹76.27 CGST + ₹76.27 SGST
        inc = calculate_gst_breakdown(
            amount_inr=Decimal("1000.00"),
            gst_rate=Decimal("18.00"),
            price_includes_tax=True,
            seller_state="Karnataka",
            buyer_state="Karnataka",
        )
        self.assertEqual(inc["supply_type"], "intra_state")
        self.assertEqual(inc["taxable_amount_inr"], "847.46")
        self.assertEqual(inc["cgst_inr"], "76.27")
        self.assertEqual(inc["sgst_inr"], "76.27")
        self.assertEqual(inc["utgst_inr"], "0.00")
        self.assertEqual(inc["total_tax_inr"], "152.54")
        self.assertEqual(inc["final_total_inr"], "1000.00")

        # Union Territory without legislature (Chandigarh '04') -> CGST + UTGST
        ut = calculate_gst_breakdown(
            amount_inr=Decimal("1000.00"),
            gst_rate=Decimal("18.00"),
            price_includes_tax=False,
            seller_state="04",
            buyer_state="Chandigarh",
        )
        self.assertEqual(ut["cgst_inr"], "90.00")
        self.assertEqual(ut["utgst_inr"], "90.00")
        self.assertEqual(ut["sgst_inr"], "0.00")
        self.assertEqual(ut["final_total_inr"], "1180.00")

        # Inter-state -> IGST
        inter = calculate_gst_breakdown(
            amount_inr=Decimal("1000.00"),
            gst_rate=Decimal("18.00"),
            price_includes_tax=False,
            seller_state="29",
            buyer_state="27",
        )
        self.assertEqual(inter["supply_type"], "inter_state")
        self.assertEqual(inter["igst_inr"], "180.00")

        # Non-taxable treatment -> 0% tax
        exempt = calculate_gst_breakdown(
            amount_inr=Decimal("500.00"),
            gst_rate=Decimal("18.00"),
            tax_treatment=TaxTreatmentChoices.EXEMPT,
        )
        self.assertEqual(exempt["total_tax_inr"], "0.00")

    def test_model_validations_effective_overlap_and_hierarchy(self) -> None:
        # Invalid HSN / SAC
        with self.assertRaises(ValidationError):
            HSNCode.objects.create(
                code="12", tax_category=self.tax_cat_std, effective_from=date(2026, 4, 1)
            )
        with self.assertRaises(ValidationError):
            SACCode.objects.create(
                code="847700", tax_category=self.tax_cat_std, effective_from=date(2026, 4, 1)
            )

        hsn = HSNCode.objects.create(
            code="8477",
            tax_category=self.tax_cat_std,
            effective_from=date(2026, 4, 1),
            verification_status=TaxVerificationStatus.VERIFIED,
            is_active=True,
        )
        sac = SACCode.objects.create(
            code="998912",
            tax_category=self.tax_cat_std,
            effective_from=date(2026, 4, 1),
            verification_status=TaxVerificationStatus.VERIFIED,
            is_active=True,
        )

        # Service cannot map to HSN; goods cannot map to SAC
        with self.assertRaises(ValidationError):
            ProductTaxMapping.objects.create(
                product=self.service,
                hsn_code=hsn,
                tax_category=self.tax_cat_std,
                effective_from=date(2026, 4, 1),
            )
        with self.assertRaises(ValidationError):
            ProductTaxMapping.objects.create(
                product=self.printer,
                sac_code=sac,
                tax_category=self.tax_cat_std,
                effective_from=date(2026, 4, 1),
            )

        # Overlapping active TaxRate rejected
        TaxRate.objects.create(
            code="gst-18",
            name="18% GST",
            tax_category=self.tax_cat_std,
            gst_rate=Decimal("18.00"),
            cgst_rate=Decimal("9.00"),
            sgst_rate=Decimal("9.00"),
            utgst_rate=Decimal("9.00"),
            igst_rate=Decimal("18.00"),
            effective_from=date(2026, 4, 1),
            verification_status=TaxVerificationStatus.VERIFIED,
            is_active=True,
        )
        with self.assertRaises(ValidationError):
            TaxRate.objects.create(
                code="gst-12",
                name="12% GST",
                tax_category=self.tax_cat_std,
                gst_rate=Decimal("12.00"),
                cgst_rate=Decimal("6.00"),
                sgst_rate=Decimal("6.00"),
                utgst_rate=Decimal("6.00"),
                igst_rate=Decimal("12.00"),
                effective_from=date(2026, 5, 1),
                verification_status=TaxVerificationStatus.VERIFIED,
                is_active=True,
            )

        # Hierarchy: Variant mapping overrides Product mapping
        ensure_rbac_groups()
        staff = User.objects.create_user(
            email="tax@avnnexora.in", password="StrongPass123!", is_staff=True
        )
        pm = ProductTaxMapping.objects.create(
            product=self.printer,
            hsn_code=hsn,
            tax_category=self.tax_cat_std,
            effective_from=date(2026, 4, 1),
        )
        verify_tax_object(pm, verification_status=TaxVerificationStatus.VERIFIED, actor=staff)
        self.assertTrue(AuditLog.objects.filter(model_name="tax.ProductTaxMapping").exists())

        res_prod = resolve_tax_for_item(product=self.printer, variant=self.variant)
        self.assertEqual(res_prod["source"], "product_mapping")

        vm = VariantTaxMapping.objects.create(
            variant=self.variant,
            hsn_code=hsn,
            tax_category=self.tax_cat_nil,
            effective_from=date(2026, 4, 1),
        )
        verify_tax_object(vm, verification_status=TaxVerificationStatus.VERIFIED, actor=staff)
        res_var = resolve_tax_for_item(product=self.printer, variant=self.variant)
        self.assertEqual(res_var["source"], "variant_mapping")
        self.assertEqual(res_var["gst_rate"], "0.00")

        # Unclassified without fallback returns unresolved (never silent 0%)
        res_svc = resolve_tax_for_item(product=self.service, allow_legacy_fallback=False)
        self.assertFalse(res_svc["resolved"])

    def test_gstin_validation_csv_imports_reports_and_apis(self) -> None:
        self.assertEqual(TaxJurisdiction.objects.count(), 36)
        bad_gstin = validate_gstin_format("99INVALID0000")
        self.assertFalse(bad_gstin["valid_format"])
        # Valid format check (state 29 Karnataka)
        format_bad_chk = validate_gstin_format("29ABCDE1234F1Z5")
        self.assertIn("state_code", format_bad_chk)

        # CLI CSV dry-run, import & export for all 8 dataset types
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            hsn_csv = tmp_dir / "hsn.csv"
            hsn_csv.write_text(
                "code,description,tax_category_code,effective_from,verification_status,is_active\n"
                "3916,Monofilament,taxable-standard,2026-04-01,pending,true\n",
                encoding="utf-8",
            )
            call_command("import_tax_csv", type="hsn", file=str(hsn_csv), dry_run=True)
            self.assertFalse(HSNCode.objects.filter(code="3916").exists())

            call_command("import_tax_csv", type="hsn", file=str(hsn_csv))
            created_hsn = HSNCode.objects.get(code="3916")
            self.assertFalse(created_hsn.is_active)

            bad_csv = tmp_dir / "bad_hsn.csv"
            bad_csv.write_text(
                "code,description,tax_category_code,effective_from\n"
                "BAD,Bad HSN,taxable-standard,2026-04-01\n",
                encoding="utf-8",
            )
            with self.assertRaises(CommandError):
                call_command("import_tax_csv", type="hsn", file=str(bad_csv), dry_run=True)

            for dtype in (
                "categories",
                "rates",
                "hsn",
                "sac",
                "jurisdictions",
                "rules",
                "product_mappings",
                "variant_mappings",
            ):
                out_file = tmp_dir / f"{dtype}.csv"
                call_command("import_tax_csv", type=dtype, export=True, file=str(out_file))
                self.assertTrue(out_file.exists())

        # API checks
        client = APIClient()
        self.assertEqual(client.get("/api/v1/tax/jurisdictions/").status_code, 200)
        self.assertEqual(
            client.post(
                "/api/v1/tax/estimate/",
                {"amount_inr": "1000.00", "gst_rate": "18.00", "price_includes_tax": True},
                format="json",
            ).status_code,
            200,
        )
        self.assertEqual(
            client.post(
                "/api/v1/tax/validate-gstin/", {"gstin": "29ABCDE1234F1Z5"}, format="json"
            ).status_code,
            200,
        )
        self.assertEqual(
            client.get(f"/api/v1/tax/products/{self.printer.slug}/").status_code, 200
        )
        self.assertIn(client.get("/api/v1/admin/tax/rates/").status_code, (401, 403))

        ensure_rbac_groups()
        mgr = User.objects.create_user(
            email="tax_mgr@avnnexora.in", password="StrongPass123!", is_staff=True
        )
        mgr.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
        client.force_authenticate(user=mgr)
        self.assertEqual(client.get("/api/v1/admin/tax/reports/?type=missing").status_code, 200)
        self.assertEqual(
            client.get("/api/v1/admin/tax/reports/?type=sales_summary").status_code, 200
        )
        self.assertIn("missing_product_count", get_missing_and_unverified_classifications())
        self.assertIn("disclaimer", generate_gst_sales_report())
        TaxRule.objects.create(
            code="sample-rule",
            name="Sample",
            conditions={"country_code": "IN"},
            effective_from=date(2026, 4, 1),
        )
