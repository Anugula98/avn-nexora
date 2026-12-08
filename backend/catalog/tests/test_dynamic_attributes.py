from __future__ import annotations

import tempfile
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
from catalog.attribute_services import (
    group_resolved_attributes,
    resolve_product_attributes,
    validate_attribute_value,
    validate_required_attributes,
)
from catalog.models import (
    AttributeDefinition,
    AttributeGroup,
    AttributeOption,
    AttributeValue,
    Brand,
    Category,
    Product,
    ProductTypeAttribute,
    ProductVariant,
)
from catalog.services import (
    compare_products,
    search_products,
    set_product_attribute,
    set_variant_attribute,
)

User = get_user_model()


class DynamicAttributeSystemTests(TestCase):
    def setUp(self) -> None:
        self.brand = Brand.objects.create(name="Bambu Lab", slug="bambu-lab")
        self.category = Category.objects.create(name="3D Printers", slug="3d-printers")
        self.product = Product.objects.create(
            name="Bambu Lab X1C",
            slug="bambu-lab-x1c",
            product_type=Product.TYPE_PRINTER,
            brand=self.brand,
            category=self.category,
            warranty_months=12,
            is_active=True,
        )
        self.variant_std = ProductVariant.objects.create(
            product=self.product,
            sku="BAM-3DP-001",
            title="0.4mm Brass",
            price_inr=Decimal("125000.00"),
            material="Hardened Steel",
            colour="Silver",
            colour_hex="#C0C0C0",
            is_active=True,
        )
        self.variant_pro = ProductVariant.objects.create(
            product=self.product,
            sku="BAM-3DP-002",
            title="0.6mm Hardened",
            price_inr=Decimal("129000.00"),
            material="Hardened Steel",
            colour="Black",
            colour_hex="#111111",
            is_active=True,
        )
        self.group_tech, _ = AttributeGroup.objects.get_or_create(
            code="technical-specifications",
            defaults={"name": "Technical Specifications", "position": 20},
        )
        self.group_temp, _ = AttributeGroup.objects.get_or_create(
            code="temperature-specifications",
            defaults={"name": "Temperature Specifications", "position": 60},
        )

    def test_all_nine_data_types_validation(self) -> None:
        # 1. text
        d_text = AttributeDefinition.objects.create(
            code="firmware_family",
            name="Firmware",
            data_type=AttributeDefinition.DATA_TYPE_TEXT,
            validation_rules={"min_length": 2, "max_length": 20},
        )
        self.assertEqual(validate_attribute_value(d_text, " Klipper "), "Klipper")
        with self.assertRaises(ValidationError):
            validate_attribute_value(d_text, "A")

        # 2. integer
        d_int = AttributeDefinition.objects.create(
            code="max_nozzle_temp",
            name="Max Nozzle Temp",
            data_type=AttributeDefinition.DATA_TYPE_INTEGER,
            validation_rules={"min": 150, "max": 400},
        )
        self.assertEqual(validate_attribute_value(d_int, "300"), "300")
        with self.assertRaises(ValidationError):
            validate_attribute_value(d_int, "99")
        with self.assertRaises(ValidationError):
            validate_attribute_value(d_int, "300.5")

        # 3. decimal
        d_dec = AttributeDefinition.objects.create(
            code="nozzle_diameter",
            name="Nozzle Diameter",
            data_type=AttributeDefinition.DATA_TYPE_DECIMAL,
            validation_rules={"min": "0.1", "max": "1.2"},
        )
        self.assertEqual(validate_attribute_value(d_dec, "0.40"), "0.4")
        with self.assertRaises(ValidationError):
            validate_attribute_value(d_dec, "2.5")

        # 4. boolean
        d_bool = AttributeDefinition.objects.create(
            code="enclosure",
            name="Enclosure",
            data_type=AttributeDefinition.DATA_TYPE_BOOLEAN,
        )
        self.assertEqual(validate_attribute_value(d_bool, "YES"), "true")
        self.assertEqual(validate_attribute_value(d_bool, "0"), "false")
        with self.assertRaises(ValidationError):
            validate_attribute_value(d_bool, "maybe")

        # 5. single_select
        d_single = AttributeDefinition.objects.create(
            code="technology",
            name="Printing Technology",
            data_type=AttributeDefinition.DATA_TYPE_SINGLE_SELECT,
        )
        AttributeOption.objects.create(attribute=d_single, code="fdm", label="FDM", value="FDM")
        self.assertEqual(validate_attribute_value(d_single, "fdm"), "FDM")
        with self.assertRaises(ValidationError):
            validate_attribute_value(d_single, "Laser")

        # 6. multi_select
        d_multi = AttributeDefinition.objects.create(
            code="supported_materials",
            name="Supported Materials",
            data_type=AttributeDefinition.DATA_TYPE_MULTI_SELECT,
        )
        AttributeOption.objects.create(attribute=d_multi, code="pla", label="PLA", value="PLA")
        AttributeOption.objects.create(attribute=d_multi, code="petg", label="PETG", value="PETG")
        self.assertEqual(validate_attribute_value(d_multi, "pla, PETG, pla"), "PLA, PETG")
        with self.assertRaises(ValidationError):
            validate_attribute_value(d_multi, "PLA, PEEK")

        # 7. range
        d_range = AttributeDefinition.objects.create(
            code="nozzle_temp_range",
            name="Nozzle Temp Range",
            data_type=AttributeDefinition.DATA_TYPE_RANGE,
        )
        self.assertEqual(validate_attribute_value(d_range, "190..220"), "190-220")
        with self.assertRaises(ValidationError):
            validate_attribute_value(d_range, "250-200")

        # 8. json
        d_json = AttributeDefinition.objects.create(
            code="build_envelope_json",
            name="Build Envelope",
            data_type=AttributeDefinition.DATA_TYPE_JSON,
        )
        self.assertEqual(
            validate_attribute_value(d_json, {"x": 256, "y": 256, "z": 256}),
            '{"x": 256, "y": 256, "z": 256}',
        )
        with self.assertRaises(ValidationError):
            validate_attribute_value(d_json, "{bad json")

        # 9. url
        d_url = AttributeDefinition.objects.create(
            code="spec_sheet_url",
            name="Spec Sheet URL",
            data_type=AttributeDefinition.DATA_TYPE_URL,
        )
        self.assertEqual(
            validate_attribute_value(d_url, "https://example.com/specs.pdf"),
            "https://example.com/specs.pdf",
        )
        with self.assertRaises(ValidationError):
            validate_attribute_value(d_url, "not-a-url")

    def test_inheritance_authoritative_fields_and_grouped_specs(self) -> None:
        d_nozzle = AttributeDefinition.objects.create(
            code="nozzle_diameter",
            name="Nozzle Diameter",
            group=self.group_tech,
            data_type=AttributeDefinition.DATA_TYPE_DECIMAL,
            unit="mm",
            is_variant_attribute=True,
            position=10,
        )
        d_temp = AttributeDefinition.objects.create(
            code="max_nozzle_temp",
            name="Max Nozzle Temp",
            group=self.group_temp,
            data_type=AttributeDefinition.DATA_TYPE_INTEGER,
            unit="C",
            position=20,
        )
        d_warranty = AttributeDefinition.objects.create(
            code="warranty_months",
            name="Warranty",
            group=self.group_tech,
            data_type=AttributeDefinition.DATA_TYPE_INTEGER,
            unit="months",
            position=30,
        )
        ProductTypeAttribute.objects.create(
            product_type=Product.TYPE_PRINTER, attribute=d_nozzle, is_required=True, position=10
        )
        ProductTypeAttribute.objects.create(
            product_type=Product.TYPE_PRINTER, attribute=d_temp, is_required=False, position=20
        )
        ProductTypeAttribute.objects.create(
            product_type=Product.TYPE_PRINTER, attribute=d_warranty, is_required=False, position=30
        )

        # Product default = 0.4, Variant Pro overrides to 0.6
        set_product_attribute(self.product, "nozzle_diameter", "Nozzle Diameter", "0.4", "mm")
        set_product_attribute(self.product, "max_nozzle_temp", "Max Nozzle Temp", "300", "C")
        set_variant_attribute(self.variant_pro, "nozzle_diameter", "0.6")

        res_std = {a["code"]: a for a in resolve_product_attributes(self.product, self.variant_std)}
        res_pro = {a["code"]: a for a in resolve_product_attributes(self.product, self.variant_pro)}

        self.assertEqual(res_std["nozzle_diameter"]["value"], "0.4")
        self.assertEqual(res_std["nozzle_diameter"]["source"], "product")
        self.assertEqual(res_pro["nozzle_diameter"]["value"], "0.6")
        self.assertEqual(res_pro["nozzle_diameter"]["source"], "variant")
        self.assertEqual(res_pro["warranty_months"]["value"], "12")
        self.assertEqual(res_pro["warranty_months"]["source"], "authoritative")

        grouped = group_resolved_attributes(list(res_pro.values()))
        self.assertEqual(len(grouped), 2)
        self.assertEqual(grouped[0]["name"], "Technical Specifications")
        self.assertEqual(grouped[1]["name"], "Temperature Specifications")

        validate_required_attributes(self.product)

        # Missing required attribute should fail validation
        d_req = AttributeDefinition.objects.create(code="technology", name="Printing Technology")
        ProductTypeAttribute.objects.create(
            product_type=Product.TYPE_PRINTER, attribute=d_req, is_required=True
        )
        with self.assertRaises(ValidationError):
            validate_required_attributes(self.product)

    def test_dynamic_filtering_range_search_facets_and_compare(self) -> None:
        d_temp = AttributeDefinition.objects.create(
            code="max_nozzle_temp",
            name="Max Nozzle Temp",
            group=self.group_temp,
            data_type=AttributeDefinition.DATA_TYPE_INTEGER,
            unit="C",
            is_filterable=True,
            is_searchable=True,
        )
        d_tech = AttributeDefinition.objects.create(
            code="technology",
            name="Technology",
            group=self.group_tech,
            data_type=AttributeDefinition.DATA_TYPE_TEXT,
            is_filterable=True,
            is_searchable=True,
        )
        ProductTypeAttribute.objects.create(product_type=Product.TYPE_PRINTER, attribute=d_temp)
        ProductTypeAttribute.objects.create(product_type=Product.TYPE_PRINTER, attribute=d_tech)

        product2 = Product.objects.create(
            name="Entry Printer",
            slug="entry-printer",
            product_type=Product.TYPE_PRINTER,
            brand=self.brand,
            category=self.category,
            is_active=True,
        )
        ProductVariant.objects.create(
            product=product2,
            sku="BAM-3DP-999",
            title="Std",
            price_inr=Decimal("25000.00"),
            is_active=True,
        )

        AttributeValue.objects.create(product=self.product, definition=d_temp, value="300")
        AttributeValue.objects.create(product=self.product, definition=d_tech, value="CoreXY FDM")
        AttributeValue.objects.create(product=product2, definition=d_temp, value="240")
        AttributeValue.objects.create(product=product2, definition=d_tech, value="Bedslinger FDM")

        high_temp = list(search_products({"min_max_nozzle_temp": "280"}))
        self.assertEqual([p.slug for p in high_temp], ["bambu-lab-x1c"])

        corexy = list(search_products({"q": "CoreXY"}))
        self.assertEqual([p.slug for p in corexy], ["bambu-lab-x1c"])

        cmp_res = compare_products([self.product.pk, product2.pk])
        self.assertEqual(len(cmp_res["attribute_rows"]), 2)

        client = APIClient()
        facets_resp = client.get("/api/v1/catalog/facets/?product_type=printer")
        self.assertEqual(facets_resp.status_code, 200)
        filters_by_code = {f["code"]: f for f in facets_resp.json()["attribute_filters"]}
        self.assertEqual(filters_by_code["max_nozzle_temp"]["min"], 240.0)
        self.assertEqual(filters_by_code["max_nozzle_temp"]["max"], 300.0)

        detail_resp = client.get(f"/api/v1/catalog/products/{self.product.slug}/")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertIn("grouped_specifications", detail_resp.json())

    def test_admin_api_rbac_and_import_command(self) -> None:
        ensure_rbac_groups()
        staff_user = User.objects.create_user(
            email="catalog@avnnexora.in",
            password="StrongPass123!",
            is_staff=True,
            is_email_verified=True,
        )
        staff_user.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))

        client = APIClient()
        # Unauthenticated blocked
        self.assertIn(
            client.get("/api/v1/admin/catalog/attribute-groups/").status_code,
            (401, 403),
        )

        client.force_authenticate(user=staff_user)
        resp = client.post(
            "/api/v1/admin/catalog/attribute-definitions/",
            {
                "code": "layer_height",
                "name": "Layer Height",
                "data_type": "range",
                "unit": "mm",
                "is_filterable": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)

        # Bad value rejected
        bad_val = client.post(
            f"/api/v1/admin/catalog/products/{self.product.pk}/attributes/",
            {"code": "layer_height", "value": "0.5-0.1"},
            format="json",
        )
        self.assertEqual(bad_val.status_code, 400)

        # Good value accepted
        good_val = client.post(
            f"/api/v1/admin/catalog/products/{self.product.pk}/attributes/",
            {"code": "layer_height", "value": "0.05-0.35"},
            format="json",
        )
        self.assertEqual(good_val.status_code, 201)

        # Management command dry-run and real import
        with tempfile.TemporaryDirectory() as tmp:
            csv_file = Path(tmp) / "defs.csv"
            csv_file.write_text(
                "code,name,group_code,data_type,unit,is_filterable\n"
                "bed_temp,Max Bed Temp,temperature-specifications,integer,C,true\n",
                encoding="utf-8",
            )
            call_command(
                "import_attributes_csv",
                type="definitions",
                file=str(csv_file),
                dry_run=True,
            )
            self.assertFalse(AttributeDefinition.objects.filter(code="bed_temp").exists())

            call_command("import_attributes_csv", type="definitions", file=str(csv_file))
            self.assertTrue(AttributeDefinition.objects.filter(code="bed_temp").exists())

            bad_file = Path(tmp) / "bad.csv"
            bad_file.write_text(
                "product_slug,attribute_code,value\nbambu-lab-x1c,bed_temp,not-an-int\n",
                encoding="utf-8",
            )
            with self.assertRaises(CommandError):
                call_command(
                    "import_attributes_csv", type="product_values", file=str(bad_file), dry_run=True
                )

    def test_all_attribute_csv_types_export_and_admin_endpoints(self) -> None:
        ensure_rbac_groups()
        staff_user = User.objects.create_user(
            email="attr_admin@avnnexora.in",
            password="StrongPass123!",
            is_staff=True,
            is_email_verified=True,
        )
        staff_user.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
        client = APIClient()
        client.force_authenticate(user=staff_user)

        # Admin AttributeGroup CRUD
        grp_res = client.post(
            "/api/v1/admin/catalog/attribute-groups/",
            {"code": "custom-group", "name": "Custom Group", "position": 99},
            format="json",
        )
        self.assertEqual(grp_res.status_code, 201)
        grp_id = grp_res.json()["id"]
        self.assertEqual(client.get("/api/v1/admin/catalog/attribute-groups/").status_code, 200)
        self.assertEqual(
            client.patch(
                f"/api/v1/admin/catalog/attribute-groups/{grp_id}/",
                {"name": "Custom Group 2"},
                format="json",
            ).status_code,
            200,
        )

        # Admin AttributeDefinition CRUD
        def_res = client.post(
            "/api/v1/admin/catalog/attribute-definitions/",
            {
                "code": "finish_type",
                "name": "Finish Type",
                "group": grp_id,
                "data_type": "single_select",
                "is_filterable": True,
            },
            format="json",
        )
        self.assertEqual(def_res.status_code, 201)
        def_id = def_res.json()["id"]
        self.assertEqual(
            client.get("/api/v1/admin/catalog/attribute-definitions/?group=custom-group").status_code,
            200,
        )
        self.assertEqual(
            client.patch(
                f"/api/v1/admin/catalog/attribute-definitions/{def_id}/",
                {"unit": "level"},
                format="json",
            ).status_code,
            200,
        )

        # Admin AttributeOption CRUD
        opt_res = client.post(
            "/api/v1/admin/catalog/attribute-options/",
            {"attribute": def_id, "code": "matte", "label": "Matte", "value": "Matte"},
            format="json",
        )
        self.assertEqual(opt_res.status_code, 201)
        opt_id = opt_res.json()["id"]
        self.assertEqual(
            client.get(f"/api/v1/admin/catalog/attribute-options/?attribute={def_id}").status_code,
            200,
        )
        self.assertEqual(
            client.patch(
                f"/api/v1/admin/catalog/attribute-options/{opt_id}/",
                {"label": "Matte Finish"},
                format="json",
            ).status_code,
            200,
        )

        # Admin ProductTypeAttribute CRUD
        map_res = client.post(
            "/api/v1/admin/catalog/product-type-attributes/",
            {"product_type": "printer", "attribute": def_id, "is_required": False},
            format="json",
        )
        self.assertEqual(map_res.status_code, 201)
        map_id = map_res.json()["id"]
        self.assertEqual(
            client.get("/api/v1/catalog/attributes/schema/?product_type=printer").status_code, 200
        )
        self.assertEqual(
            client.get(
                "/api/v1/admin/catalog/product-type-attributes/?product_type=printer"
            ).status_code,
            200,
        )
        self.assertEqual(
            client.patch(
                f"/api/v1/admin/catalog/product-type-attributes/{map_id}/",
                {"position": 5},
                format="json",
            ).status_code,
            200,
        )

        # Product & Variant attribute value GET/POST/DELETE
        self.assertEqual(
            client.post(
                f"/api/v1/admin/catalog/products/{self.product.pk}/attributes/",
                {"code": "finish_type", "value": "Matte"},
                format="json",
            ).status_code,
            201,
        )
        self.assertEqual(
            client.get(
                f"/api/v1/admin/catalog/products/{self.product.pk}/attributes/"
            ).status_code,
            200,
        )
        self.assertEqual(
            client.post(
                f"/api/v1/admin/catalog/variants/{self.variant_std.pk}/attributes/",
                {"code": "finish_type", "value": "Matte"},
                format="json",
            ).status_code,
            201,
        )
        self.assertEqual(
            client.get(
                f"/api/v1/admin/catalog/variants/{self.variant_std.pk}/attributes/"
            ).status_code,
            200,
        )
        self.assertEqual(
            client.delete(
                f"/api/v1/admin/catalog/variants/{self.variant_std.pk}/attributes/?code=finish_type"
            ).status_code,
            204,
        )
        self.assertEqual(
            client.delete(
                f"/api/v1/admin/catalog/products/{self.product.pk}/attributes/?code=finish_type"
            ).status_code,
            204,
        )

        # Cleanup DELETE endpoints
        self.assertEqual(
            client.delete(
                f"/api/v1/admin/catalog/product-type-attributes/{map_id}/"
            ).status_code,
            204,
        )
        self.assertEqual(
            client.delete(f"/api/v1/admin/catalog/attribute-options/{opt_id}/").status_code, 204
        )
        self.assertEqual(
            client.delete(
                f"/api/v1/admin/catalog/attribute-definitions/{def_id}/"
            ).status_code,
            204,
        )
        self.assertEqual(
            client.delete(f"/api/v1/admin/catalog/attribute-groups/{grp_id}/").status_code, 204
        )

        # CLI CSV import & export for all 6 dataset types
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            datasets = [
                ("groups", "code,name,position\ng-csv,CSV Group,1\n"),
                ("definitions", "code,name,group_code,data_type\ncsv_attr,CSV Attr,g-csv,text\n"),
                ("options", "attribute_code,code,label,value\ncsv_attr,opt1,Opt 1,Opt 1\n"),
                ("mappings", "product_type,attribute_code,is_required\nprinter,csv_attr,false\n"),
                (
                    "product_values",
                    f"product_slug,attribute_code,value\n{self.product.slug},csv_attr,hello\n",
                ),
                (
                    "variant_values",
                    f"variant_sku,attribute_code,value\n{self.variant_std.sku},csv_attr,world\n",
                ),
            ]
            for dtype, body in datasets:
                in_path = tmp_dir / f"{dtype}.csv"
                out_path = tmp_dir / f"{dtype}_out.csv"
                in_path.write_text(body, encoding="utf-8")
                call_command("import_attributes_csv", type=dtype, file=str(in_path))
                call_command("import_attributes_csv", type=dtype, export=True, file=str(out_path))
                self.assertTrue(out_path.exists())
