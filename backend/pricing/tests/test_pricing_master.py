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

from accounts.rbac import ROLE_CUSTOMER, ROLE_PRODUCT_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from b2b.models import Organisation, OrganisationMembership, OrganisationPriceListItem
from catalog.models import Brand, Category, Product, ProductVariant
from pricing.master_services import (
    calculate_sku_margin,
    generate_pricing_profitability_report,
    resolve_sku_price,
    update_price_list_item_with_history,
)
from pricing.models import (
    CostPrice,
    Currency,
    CurrencyExchangeRate,
    CustomerPriceGroup,
    PriceHistory,
    PriceList,
    PriceListItem,
    PricingRule,
    QuantityPriceTier,
)

User = get_user_model()


class PricingMasterTests(TestCase):
    def setUp(self) -> None:
        self.brand = Brand.objects.create(name="AVN Nexora", slug="avn-nexora")
        self.category = Category.objects.create(name="Filaments", slug="filaments")
        self.product = Product.objects.create(
            name="AVN PLA+",
            slug="avn-pla-plus",
            product_type=Product.TYPE_FILAMENT,
            brand=self.brand,
            category=self.category,
            is_active=True,
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku="AVN-PLAP-001",
            title="Jet Black / 1 kg",
            price_inr=Decimal("599.00"),
            mrp_inr=Decimal("1299.00"),
            gst_rate=Decimal("18.00"),
            hsn_code="3916",
            is_active=True,
        )
        self.inr = Currency.objects.get(code="INR")
        self.retail_list = PriceList.objects.get(code="retail-inr")
        self.eff = date(2026, 4, 1)

    def test_retail_wholesale_b2b_gating_tiers_and_customer_specific(self) -> None:
        from checkout.sellers import get_default_seller

        seller = get_default_seller()
        seller.gstin = "29AABCA0000A1Z5"
        seller.save(update_fields=["gstin"])
        PriceListItem.objects.create(
            price_list=self.retail_list,
            variant=self.variant,
            selling_price=Decimal("599.00"),
            mrp=Decimal("1299.00"),
            minimum_selling_price=Decimal("450.00"),
            effective_from=self.eff,
        )
        # Retail anonymous resolution
        r_retail = resolve_sku_price(variant=self.variant, quantity=1, on_date=self.eff)
        self.assertEqual(r_retail["unit_price"], "599.00")
        self.assertEqual(r_retail["discount_vs_mrp_percent"], "53.89")
        self.assertIsNotNone(r_retail["gst_breakdown"])
        assert r_retail["gst_breakdown"] is not None
        self.assertEqual(r_retail["gst_breakdown"]["taxable_amount_inr"], "507.63")

        # Wholesale list requires B2B approval
        ws_group = CustomerPriceGroup.objects.get(code="wholesale")
        ws_list = PriceList.objects.create(
            code="wholesale-inr",
            name="Wholesale INR",
            currency=self.inr,
            customer_price_group=ws_group,
            priority=20,
            price_includes_tax=False,
            effective_from=self.eff,
        )
        ws_item = PriceListItem.objects.create(
            price_list=ws_list,
            variant=self.variant,
            selling_price=Decimal("499.00"),
            mrp=Decimal("1299.00"),
            effective_from=self.eff,
        )
        QuantityPriceTier.objects.create(
            price_list_item=ws_item,
            minimum_quantity=5,
            maximum_quantity=9,
            pricing_method=QuantityPriceTier.METHOD_DISCOUNT,
            discount_percentage=Decimal("10.00"),
            effective_from=self.eff,
        )

        ensure_rbac_groups()
        b2c_user = User.objects.create_user(email="b2c@avnnexora.in", password="StrongPass123!")
        b2c_user.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
        # Unapproved user requesting wholesale falls back to retail
        blocked_ws = resolve_sku_price(
            variant=self.variant,
            quantity=5,
            user=b2c_user,
            customer_group_code="wholesale",
            on_date=self.eff,
        )
        self.assertEqual(blocked_ws["source"], "default_price_list")
        self.assertEqual(blocked_ws["unit_price"], "599.00")

        # Approved B2B user gets wholesale + 5-unit tier discount (499 - 10% = 449.10)
        org = Organisation.objects.create(
            legal_name="Acme Print Labs",
            gstin="29ABCDE1234F1Z5",
            address_line1="12 Industrial Estate",
            city="Bengaluru",
            state="Karnataka",
            pin_code="560001",
            status=Organisation.STATUS_VERIFIED,
        )
        OrganisationMembership.objects.create(organisation=org, user=b2c_user, is_active=True)
        allowed_ws = resolve_sku_price(
            variant=self.variant,
            quantity=5,
            user=b2c_user,
            customer_group_code="wholesale",
            on_date=self.eff,
        )
        self.assertEqual(allowed_ws["source"], "customer_group")
        self.assertEqual(allowed_ws["unit_price"], "449.10")

        # Customer-specific OrganisationPriceListItem takes highest priority
        OrganisationPriceListItem.objects.create(
            organisation=org,
            variant_id=self.variant.pk,
            min_quantity=1,
            negotiated_unit_price_inr=Decimal("420.00"),
        )
        cust_spec = resolve_sku_price(
            variant=self.variant, user=b2c_user, customer_group_code="wholesale", on_date=self.eff
        )
        self.assertEqual(cust_spec["source"], "customer_specific")
        self.assertEqual(cust_spec["unit_price"], "420.00")

    def test_validations_overlap_history_and_margin_calculator(self) -> None:
        # MRP < selling_price rejected
        with self.assertRaises(ValidationError):
            PriceListItem.objects.create(
                price_list=self.retail_list,
                variant=self.variant,
                selling_price=Decimal("1500.00"),
                mrp=Decimal("1299.00"),
                effective_from=self.eff,
            )

        item = update_price_list_item_with_history(
            price_list=self.retail_list,
            variant=self.variant,
            new_selling_price=Decimal("599.00"),
            new_mrp=Decimal("1299.00"),
            effective_from=self.eff,
            reason="Initial retail seed",
        )
        # Overlapping active PriceListItem rejected
        with self.assertRaises(ValidationError):
            PriceListItem.objects.create(
                price_list=self.retail_list,
                variant=self.variant,
                selling_price=Decimal("580.00"),
                effective_from=date(2026, 5, 1),
            )

        # Price update writes immutable PriceHistory + AuditLog
        update_price_list_item_with_history(
            price_list=self.retail_list,
            variant=self.variant,
            new_selling_price=Decimal("579.00"),
            new_mrp=Decimal("1299.00"),
            effective_from=self.eff,
            reason="Promo adjustment",
        )
        self.assertEqual(PriceHistory.objects.count(), 2)
        self.assertTrue(AuditLog.objects.filter(model_name="pricing.PriceListItem").exists())
        hist = PriceHistory.objects.first()
        assert hist is not None
        with self.assertRaises(PermissionError):
            hist.save()
        with self.assertRaises(PermissionError):
            hist.delete()

        # Overlapping QuantityPriceTier rejected
        QuantityPriceTier.objects.create(
            price_list_item=item,
            minimum_quantity=2,
            maximum_quantity=5,
            discount_percentage=Decimal("5.00"),
            effective_from=self.eff,
        )
        with self.assertRaises(ValidationError):
            QuantityPriceTier.objects.create(
                price_list_item=item,
                minimum_quantity=4,
                maximum_quantity=10,
                discount_percentage=Decimal("8.00"),
                effective_from=self.eff,
            )

        # CostPrice & Margin Calculator (₹599 incl 18% GST -> ₹507.63 rev - ₹405 = ₹102.63)
        CostPrice.objects.create(
            variant=self.variant,
            currency=self.inr,
            procurement_cost=Decimal("320.00"),
            packaging_cost=Decimal("25.00"),
            shipping_cost=Decimal("60.00"),
            effective_from=self.eff,
        )
        margin = calculate_sku_margin(
            variant=self.variant,
            selling_price_incl_gst=Decimal("599.00"),
            gst_rate_override=Decimal("18.00"),
            on_date=self.eff,
        )
        self.assertEqual(margin["revenue_excl_gst"], "507.63")
        self.assertEqual(margin["total_estimated_cost"], "405.00")
        self.assertEqual(margin["estimated_contribution"], "102.63")
        self.assertEqual(margin["contribution_margin_percent"], "20.22")
        self.assertIn("total_active_skus", generate_pricing_profitability_report())

    def test_csv_import_export_cost_confidentiality_and_apis(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            sku = self.variant.sku
            datasets = [
                (
                    "currencies",
                    "code,name,symbol,decimal_places,is_default,is_active\n"
                    "EUR,Euro,€,2,false,false\n",
                ),
                (
                    "customer_price_groups",
                    "code,name,priority,requires_approval\nschool,School,80,false\n",
                ),
                (
                    "price_lists",
                    "code,name,currency_code,customer_group_code,effective_from\n"
                    "school-inr,School INR,INR,school,2026-04-01\n",
                ),
                (
                    "price_list_items",
                    "price_list_code,variant_sku,selling_price,mrp,effective_from\n"
                    f"school-inr,{sku},520.00,1299.00,2026-04-01\n",
                ),
                (
                    "quantity_price_tiers",
                    "price_list_code,variant_sku,minimum_quantity,maximum_quantity,"
                    "pricing_method,discount_percentage,effective_from\n"
                    f"school-inr,{sku},10,,discount_percentage,12.00,2026-04-01\n",
                ),
                (
                    "cost_prices",
                    "variant_sku,currency_code,procurement_cost,effective_from\n"
                    f"{sku},INR,350.00,2026-04-01\n",
                ),
                (
                    "pricing_rules",
                    "code,name,conditions,actions,priority,effective_from\n"
                    'fil-rule,Fil Rule,"{""product_type"": ""filament"", ""min_quantity"": 2}",'
                    '"{""discount_percentage"": ""5.00""}",10,2026-04-01\n',
                ),
                (
                    "currency_exchange_rates",
                    "source_currency,target_currency,exchange_rate,effective_from,is_active\n"
                    "EUR,INR,90.500000,2026-04-01,false\n",
                ),
            ]
            for dtype, body in datasets:
                in_path = tmp_dir / f"{dtype}.csv"
                out_path = tmp_dir / f"{dtype}_out.csv"
                in_path.write_text(body, encoding="utf-8")
                call_command("import_pricing_csv", type=dtype, file=str(in_path), dry_run=True)
                call_command("import_pricing_csv", type=dtype, file=str(in_path))
                call_command("import_pricing_csv", type=dtype, export=True, file=str(out_path))
                self.assertTrue(out_path.exists())

            bad_csv = tmp_dir / "bad.csv"
            bad_csv.write_text(
                "price_list_code,variant_sku,selling_price,effective_from\n"
                "unknown-list,BAD-SKU,100.00,2026-04-01\n",
                encoding="utf-8",
            )
            with self.assertRaises(CommandError):
                call_command(
                    "import_pricing_csv",
                    type="price_list_items",
                    file=str(bad_csv),
                    dry_run=True,
                )

        client = APIClient()
        self.assertEqual(client.get("/api/v1/pricing/currencies/").status_code, 200)
        self.assertEqual(client.get("/api/v1/pricing/customer-groups/").status_code, 200)
        self.assertEqual(
            client.get(
                f"/api/v1/pricing/resolve/?sku={self.variant.sku}&quantity=2"
            ).status_code,
            200,
        )
        # Cost prices & margin reports blocked for anonymous / non-admin users
        self.assertIn(client.get("/api/v1/admin/pricing/cost-prices/").status_code, (401, 403))
        self.assertIn(client.get("/api/v1/admin/pricing/margins/").status_code, (401, 403))

        ensure_rbac_groups()
        mgr = User.objects.create_user(
            email="pricing_mgr@avnnexora.in", password="StrongPass123!", is_staff=True
        )
        mgr.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
        client.force_authenticate(user=mgr)
        self.assertEqual(client.get("/api/v1/admin/pricing/cost-prices/").status_code, 200)
        self.assertEqual(
            client.get(f"/api/v1/admin/pricing/margins/?sku={self.variant.sku}").status_code, 200
        )
        self.assertEqual(client.get("/api/v1/admin/pricing/history/").status_code, 200)
        self.assertEqual(PricingRule.objects.count(), 1)
        self.assertEqual(CurrencyExchangeRate.objects.count(), 1)
