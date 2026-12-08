from datetime import date
from django.db import migrations

CUSTOMER_PRICE_GROUPS = [
    ("retail", "Retail", "Regular B2C customers", 10, False),
    ("wholesale", "Wholesale", "Approved bulk buyers", 20, True),
    ("dealer", "Dealer", "Authorized dealers", 30, True),
    ("distributor", "Distributor", "Authorized distribution partners", 40, True),
    ("corporate", "Corporate", "Business & enterprise customers", 50, False),
    ("educational", "Educational", "Schools, colleges & labs", 60, False),
    ("vip", "VIP", "Loyalty & priority customers", 70, False),
]


def seed_pricing_defaults(apps, schema_editor):
    Currency = apps.get_model("pricing", "Currency")
    CustomerPriceGroup = apps.get_model("pricing", "CustomerPriceGroup")
    PriceList = apps.get_model("pricing", "PriceList")
    PriceListItem = apps.get_model("pricing", "PriceListItem")
    ProductVariant = apps.get_model("catalog", "ProductVariant")

    inr, _ = Currency.objects.get_or_create(
        code="INR",
        defaults={
            "name": "Indian Rupee",
            "symbol": "₹",
            "decimal_places": 2,
            "is_default": True,
            "is_active": True,
        },
    )

    retail_group = None
    for code, name, desc, prio, req_app in CUSTOMER_PRICE_GROUPS:
        grp, _ = CustomerPriceGroup.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "description": desc,
                "priority": prio,
                "requires_approval": req_app,
                "is_active": True,
            },
        )
        if code == "retail":
            retail_group = grp

    eff = date(2026, 4, 1)
    retail_list, _ = PriceList.objects.get_or_create(
        code="retail-inr",
        defaults={
            "name": "Default Retail INR",
            "description": "Default B2C INR retail price list migrated from SKU master",
            "currency": inr,
            "customer_price_group": retail_group,
            "priority": 100,
            "price_includes_tax": True,
            "effective_from": eff,
            "is_default": True,
            "is_active": True,
        },
    )

    for variant in ProductVariant.objects.all():
        PriceListItem.objects.get_or_create(
            price_list=retail_list,
            variant=variant,
            effective_from=eff,
            defaults={
                "selling_price": variant.price_inr,
                "mrp": variant.mrp_inr,
                "is_active": variant.is_active,
            },
        )


def unseed_pricing_defaults(apps, schema_editor):
    PriceList = apps.get_model("pricing", "PriceList")
    CustomerPriceGroup = apps.get_model("pricing", "CustomerPriceGroup")
    PriceList.objects.filter(code="retail-inr").delete()
    CustomerPriceGroup.objects.filter(
        code__in=[c for c, _, _, _, _ in CUSTOMER_PRICE_GROUPS]
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("pricing", "0002_currency_customerpricegroup_pricingrule_costprice_and_more"),
        ("catalog", "0011_seed_compatibility_types"),
    ]

    operations = [
        migrations.RunPython(seed_pricing_defaults, unseed_pricing_defaults),
    ]
