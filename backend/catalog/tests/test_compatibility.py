from __future__ import annotations

import tempfile
from decimal import Decimal
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.rbac import ROLE_PRODUCT_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from catalog.compatibility_services import (
    check_compatibility,
    validate_rule_conditions,
    verify_product_compatibility,
    verify_variant_compatibility,
)
from catalog.models import (
    AttributeDefinition,
    Brand,
    Category,
    CompatibilityRule,
    CompatibilityType,
    Product,
    ProductCompatibility,
    ProductVariant,
    VariantCompatibility,
    VerificationStatusChoices,
)
from catalog.services import set_product_attribute, set_variant_attribute

User = get_user_model()


class ProductCompatibilityTests(TestCase):
    def setUp(self) -> None:
        self.brand = Brand.objects.create(name="Bambu Lab", slug="bambu-lab")
        self.cat_printer = Category.objects.create(name="Printers", slug="printers")
        self.cat_filament = Category.objects.create(name="Filaments", slug="filaments")

        self.printer = Product.objects.create(
            name="Bambu Lab A1",
            slug="bambu-lab-a1",
            product_type=Product.TYPE_PRINTER,
            brand=self.brand,
            category=self.cat_printer,
            is_active=True,
        )
        self.filament = Product.objects.create(
            name="AVN PLA+",
            slug="avn-pla-plus",
            product_type=Product.TYPE_FILAMENT,
            brand=self.brand,
            category=self.cat_filament,
            is_active=True,
        )
        self.nozzle = Product.objects.create(
            name="Hardened Nozzle",
            slug="hardened-nozzle",
            product_type=Product.TYPE_SPARE_PART,
            brand=self.brand,
            category=self.cat_printer,
            is_active=True,
        )

        self.printer_var = ProductVariant.objects.create(
            product=self.printer, sku="BAM-A1-001", title="Standard", price_inr=Decimal("35000.00")
        )
        self.fil_var_175 = ProductVariant.objects.create(
            product=self.filament,
            sku="AVN-PLA-175",
            title="1.75mm",
            material="PLA",
            price_inr=Decimal("799.00"),
        )
        self.fil_var_285 = ProductVariant.objects.create(
            product=self.filament,
            sku="AVN-PLA-285",
            title="2.85mm",
            material="PLA",
            price_inr=Decimal("899.00"),
        )

        self.type_compat = CompatibilityType.objects.get(code="compatible_with")
        self.type_incompat = CompatibilityType.objects.get(code="not_compatible_with")
        self.type_replace = CompatibilityType.objects.get(code="replacement_for")
        self.type_material = CompatibilityType.objects.get(code="material_for")

    def test_self_reference_and_duplicate_prevention(self) -> None:
        with self.assertRaises(ValidationError):
            ProductCompatibility.objects.create(
                source_product=self.printer,
                target_product=self.printer,
                compatibility_type=self.type_compat,
            )

        with self.assertRaises(ValidationError):
            VariantCompatibility.objects.create(
                source_variant=self.printer_var,
                target_variant=self.printer_var,
                compatibility_type=self.type_compat,
            )

        ProductCompatibility.objects.create(
            source_product=self.printer,
            target_product=self.filament,
            compatibility_type=self.type_compat,
        )
        with self.assertRaises((ValidationError, IntegrityError)):
            ProductCompatibility.objects.create(
                source_product=self.printer,
                target_product=self.filament,
                compatibility_type=self.type_compat,
            )

    def test_directional_vs_symmetric_and_priority_resolution(self) -> None:
        # Directional replacement_for does NOT reverse
        ProductCompatibility.objects.create(
            source_product=self.nozzle,
            target_product=self.printer,
            compatibility_type=self.type_replace,
            verification_status=VerificationStatusChoices.VERIFIED,
            verification_source="Official specification",
            is_active=True,
        )
        fwd = check_compatibility(self.nozzle, self.printer)
        rev = check_compatibility(self.printer, self.nozzle)
        self.assertEqual(fwd["status"], "compatible")
        self.assertEqual(fwd["relationship"], "replacement_for")
        self.assertEqual(rev["status"], "unknown")

        # Symmetric product compatibility works both ways
        prod_link = ProductCompatibility.objects.create(
            source_product=self.printer,
            target_product=self.filament,
            compatibility_type=self.type_compat,
            verification_status=VerificationStatusChoices.PENDING,
            is_active=False,
        )
        # Unverified link is NOT treated as compatible
        self.assertEqual(check_compatibility(self.printer, self.filament)["status"], "unknown")

        ensure_rbac_groups()
        staff = User.objects.create_user(
            email="compat@avnnexora.in", password="StrongPass123!", is_staff=True
        )
        verify_product_compatibility(
            prod_link,
            verification_status=VerificationStatusChoices.VERIFIED,
            verification_source="Official Bambu Lab Wiki",
            actor=staff,
        )
        self.assertTrue(
            AuditLog.objects.filter(model_name="catalog.ProductCompatibility").exists()
        )
        self.assertEqual(check_compatibility(self.filament, self.printer)["status"], "compatible")

        # Verified variant incompatibility overrides verified product compatibility
        var_incompat = VariantCompatibility.objects.create(
            source_variant=self.printer_var,
            target_variant=self.fil_var_285,
            compatibility_type=self.type_incompat,
            verification_status=VerificationStatusChoices.PENDING,
            is_active=False,
        )
        verify_variant_compatibility(
            var_incompat,
            verification_status=VerificationStatusChoices.VERIFIED,
            verification_source="Physical 2.85mm feed test",
            actor=staff,
        )
        v_res = check_compatibility(
            self.printer,
            self.filament,
            source_variant=self.printer_var,
            target_variant=self.fil_var_285,
        )
        self.assertEqual(v_res["status"], "incompatible")
        self.assertEqual(v_res["basis"], "verified_variant")

    def test_rule_engine_unknown_safety_override_and_variant_attributes(self) -> None:
        with self.assertRaises(ValidationError):
            validate_rule_conditions({"source_attr": "x", "operator": "eval", "value": "1"})

        # Set up attributes
        set_product_attribute(self.printer, "technology", "Technology", "FDM")
        set_product_attribute(
            self.printer, "supported_materials", "Supported Materials", "PLA, PETG"
        )
        set_product_attribute(
            self.printer, "nozzle_temp_range", "Nozzle Temp Range", "180-300", "C"
        )
        set_product_attribute(self.filament, "diameter", "Diameter", "1.75", "mm")
        set_variant_attribute(self.fil_var_285, "diameter", "2.85")

        CompatibilityRule.objects.create(
            code="fdm-filament-rule",
            name="FDM Filament Rule",
            source_product_type=Product.TYPE_PRINTER,
            target_product_type=Product.TYPE_FILAMENT,
            compatibility_type=self.type_material,
            conditions={
                "and": [
                    {"source_attr": "technology", "operator": "eq", "value": "FDM"},
                    {
                        "source_attr": "supported_materials",
                        "operator": "intersects",
                        "target_attr": "material",
                    },
                    {
                        "source_attr": "nozzle_temp_range",
                        "operator": "range_contains",
                        "target_attr": "recommended_temp",
                    },
                ]
            },
            priority=20,
            is_active=True,
        )

        # Missing recommended_temp -> must evaluate to UNKNOWN, not compatible
        res_missing = check_compatibility(
            self.printer,
            self.filament,
            source_variant=self.printer_var,
            target_variant=self.fil_var_175,
        )
        self.assertEqual(res_missing["status"], "unknown")

        # Now add recommended_temp=210 -> potential_compatible (rule-based)
        AttributeDefinition.objects.update_or_create(
            code="recommended_temp",
            product_type="",
            defaults={
                "name": "Recommended Temp",
                "data_type": AttributeDefinition.DATA_TYPE_INTEGER,
            },
        )
        set_product_attribute(self.filament, "recommended_temp", "Recommended Temp", "210", "C")
        res_match = check_compatibility(
            self.printer,
            self.filament,
            source_variant=self.printer_var,
            target_variant=self.fil_var_175,
        )
        self.assertEqual(res_match["status"], "potential_compatible")
        self.assertFalse(res_match["is_verified"])

        # Add safety negative rule for 2.85mm filament -> incompatible overrides positive rule
        CompatibilityRule.objects.create(
            code="reject-285mm",
            name="Reject 2.85mm on 1.75mm printers",
            source_product_type=Product.TYPE_PRINTER,
            target_product_type=Product.TYPE_FILAMENT,
            compatibility_type=self.type_incompat,
            conditions={"source_attr": "technology", "operator": "eq", "value": "FDM"},
            priority=50,
            is_active=True,
        )
        res_blocked = check_compatibility(self.printer, self.filament)
        self.assertEqual(res_blocked["status"], "incompatible")

    def test_csv_import_export_and_apis(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_file = Path(tmp) / "pc.csv"
            csv_file.write_text(
                "source_product_slug,target_product_slug,compatibility_type_code,"
                "verification_status,verification_source,notes,is_active\n"
                "bambu-lab-a1,avn-pla-plus,compatible_with,pending,Pending test,Note,true\n",
                encoding="utf-8",
            )
            call_command(
                "import_compatibility_csv",
                type="product_compatibilities",
                file=str(csv_file),
                dry_run=True,
            )
            self.assertEqual(ProductCompatibility.objects.count(), 0)

            call_command(
                "import_compatibility_csv",
                type="product_compatibilities",
                file=str(csv_file),
            )
            created = ProductCompatibility.objects.get()
            # Unverified import must NOT be auto-activated
            self.assertFalse(created.is_active)

            bad_file = Path(tmp) / "bad.csv"
            bad_file.write_text(
                "source_product_slug,target_product_slug,compatibility_type_code\n"
                "bambu-lab-a1,bambu-lab-a1,compatible_with\n",
                encoding="utf-8",
            )
            with self.assertRaises(CommandError):
                call_command(
                    "import_compatibility_csv",
                    type="product_compatibilities",
                    file=str(bad_file),
                    dry_run=True,
                )

        # Public & RBAC Admin APIs
        client = APIClient()
        self.assertEqual(client.get("/api/v1/catalog/compatibility/types/").status_code, 200)
        self.assertEqual(
            client.get(
                f"/api/v1/catalog/compatibility/check/?source_product={self.printer.slug}"
                f"&target_product={self.filament.slug}"
            ).status_code,
            200,
        )
        self.assertEqual(
            client.get(f"/api/v1/catalog/products/{self.printer.slug}/compatible/").status_code,
            200,
        )
        self.assertIn(
            client.get("/api/v1/admin/catalog/product-compatibilities/").status_code, (401, 403)
        )

        ensure_rbac_groups()
        staff = User.objects.create_user(
            email="mgr@avnnexora.in", password="StrongPass123!", is_staff=True
        )
        staff.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
        client.force_authenticate(user=staff)
        link = ProductCompatibility.objects.first()
        assert link is not None
        verify_resp = client.post(
            f"/api/v1/admin/catalog/product-compatibilities/{link.pk}/verify/",
            {"verification_status": "verified", "verification_source": "Official datasheet"},
            format="json",
        )
        self.assertEqual(verify_resp.status_code, 200)
        self.assertTrue(verify_resp.json()["is_active"])

    def test_compatibility_operators_bundle_csv_types_and_admin_crud(self) -> None:
        from catalog.compatibility_services import (
            evaluate_rule_conditions,
            get_product_compatibility_bundle,
        )

        # Exercise operators: neq, gt, gte, lt, lte, in, not_in, contains, or
        src = {"diam": "1.75", "temp": "250", "tags": "fdm, corexy"}
        tgt = {"diam": "2.85", "temp": "210", "list": "PLA, PETG"}
        self.assertEqual(
            evaluate_rule_conditions(
                {
                    "or": [
                        {"source_attr": "diam", "operator": "neq", "target_attr": "diam"},
                        {"source_attr": "temp", "operator": "gt", "value": "300"},
                    ]
                },
                src,
                tgt,
            ),
            "match",
        )
        for op, rhs in [("gte", "250"), ("lt", "300"), ("lte", "250")]:
            cond = {"source_attr": "temp", "operator": op, "value": rhs}
            self.assertEqual(evaluate_rule_conditions(cond, src, tgt), "match")
        self.assertEqual(
            evaluate_rule_conditions(
                {"source_attr": "diam", "operator": "in", "value": "1.75, 2.85"}, src, tgt
            ),
            "match",
        )
        self.assertEqual(
            evaluate_rule_conditions(
                {"source_attr": "diam", "operator": "not_in", "value": "2.85, 3.00"}, src, tgt
            ),
            "match",
        )
        self.assertEqual(
            evaluate_rule_conditions(
                {"source_attr": "tags", "operator": "contains", "value": "corexy"}, src, tgt
            ),
            "match",
        )

        # Verified links + bundle categorization
        ProductCompatibility.objects.create(
            source_product=self.printer,
            target_product=self.filament,
            compatibility_type=self.type_material,
            verification_status=VerificationStatusChoices.VERIFIED,
            verification_source="Lab",
            is_active=True,
        )
        ProductCompatibility.objects.create(
            source_product=self.printer,
            target_product=self.nozzle,
            compatibility_type=self.type_replace,
            verification_status=VerificationStatusChoices.VERIFIED,
            verification_source="Lab",
            is_active=True,
        )
        bundle = get_product_compatibility_bundle(self.printer)
        self.assertEqual(len(bundle["materials"]), 1)
        self.assertEqual(len(bundle["spare_parts"]), 1)

        # Admin endpoints & CSV export/import for all 4 compatibility types
        ensure_rbac_groups()
        staff = User.objects.create_user(
            email="compat_admin@avnnexora.in", password="StrongPass123!", is_staff=True
        )
        staff.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
        client = APIClient()
        client.force_authenticate(user=staff)

        self.assertEqual(
            client.get("/api/v1/admin/catalog/compatibility-types/").status_code, 200
        )
        self.assertEqual(
            client.post(
                "/api/v1/admin/catalog/compatibility-types/",
                {"code": "bundle_with", "name": "Bundle With", "is_symmetric": True},
                format="json",
            ).status_code,
            201,
        )
        self.assertEqual(
            client.get(
                f"/api/v1/admin/catalog/product-compatibilities/?source_product={self.printer.slug}"
                "&verification_status=verified&product_type=printer"
            ).status_code,
            200,
        )

        # Variant compatibility POST + verify
        vc_res = client.post(
            "/api/v1/admin/catalog/variant-compatibilities/",
            {
                "source_variant": self.printer_var.pk,
                "target_variant": self.fil_var_175.pk,
                "compatibility_type": self.type_compat.pk,
            },
            format="json",
        )
        self.assertEqual(vc_res.status_code, 201)
        vc_id = vc_res.json()["id"]
        self.assertEqual(
            client.get(
                f"/api/v1/admin/catalog/variant-compatibilities/?sku={self.printer_var.sku}"
            ).status_code,
            200,
        )
        self.assertEqual(
            client.post(
                f"/api/v1/admin/catalog/variant-compatibilities/{vc_id}/verify/",
                {"verification_status": "verified", "verification_source": "Spec"},
                format="json",
            ).status_code,
            200,
        )

        # Rule POST / PATCH / DELETE
        r_res = client.post(
            "/api/v1/admin/catalog/compatibility-rules/",
            {
                "code": "api-rule",
                "name": "API Rule",
                "source_product_type": "printer",
                "target_product_type": "filament",
                "compatibility_type": self.type_material.pk,
                "conditions": {"source_attr": "technology", "operator": "eq", "value": "FDM"},
            },
            format="json",
        )
        self.assertEqual(r_res.status_code, 201)
        rule_id = r_res.json()["id"]
        self.assertEqual(client.get("/api/v1/admin/catalog/compatibility-rules/").status_code, 200)
        self.assertEqual(
            client.patch(
                f"/api/v1/admin/catalog/compatibility-rules/{rule_id}/",
                {"priority": 5},
                format="json",
            ).status_code,
            200,
        )
        self.assertEqual(
            client.delete(f"/api/v1/admin/catalog/compatibility-rules/{rule_id}/").status_code, 204
        )

        # CLI import & export for all 4 compatibility types
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            datasets = [
                ("types", "code,name,is_symmetric,is_active\ncsv_type,CSV Type,true,true\n"),
                (
                    "variant_compatibilities",
                    f"source_variant_sku,target_variant_sku,compatibility_type_code,"
                    f"verification_status,is_active\n"
                    f"{self.printer_var.sku},{self.fil_var_285.sku},csv_type,pending,true\n",
                ),
                (
                    "rules",
                    'code,name,source_product_type,target_product_type,compatibility_type_code,'
                    'conditions,priority,is_active\n'
                    'csv-rule,CSV Rule,printer,filament,csv_type,'
                    '"{""source_attr"": ""technology"", ""operator"": ""eq"", ""value"": ""FDM""}",'
                    '20,true\n',
                ),
            ]
            for dtype, body in datasets:
                in_path = tmp_dir / f"{dtype}.csv"
                out_path = tmp_dir / f"{dtype}_out.csv"
                in_path.write_text(body, encoding="utf-8")
                call_command("import_compatibility_csv", type=dtype, file=str(in_path))
                call_command(
                    "import_compatibility_csv", type=dtype, export=True, file=str(out_path)
                )
                self.assertTrue(out_path.exists())
