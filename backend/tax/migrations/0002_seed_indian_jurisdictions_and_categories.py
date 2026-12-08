from django.db import migrations

TAX_CATEGORIES = [
    ("taxable-standard", "Taxable Goods & Services", "Standard taxable supply under GST", "taxable"),
    ("nil-rated", "Nil-Rated Supply", "0% nil-rated GST supply", "nil_rated"),
    ("exempt", "Exempt Supply", "Exempt from GST by notification", "exempt"),
    ("zero-rated", "Zero-Rated Export / SEZ", "Zero-rated export or SEZ supply", "zero_rated"),
    ("non-gst", "Non-GST Supply", "Outside the scope of GST", "non_gst"),
]

INDIAN_JURISDICTIONS = [
    ("01", "Jammu & Kashmir", "ut_with_legislature"),
    ("02", "Himachal Pradesh", "state"),
    ("03", "Punjab", "state"),
    ("04", "Chandigarh", "ut_without_legislature"),
    ("05", "Uttarakhand", "state"),
    ("06", "Haryana", "state"),
    ("07", "Delhi", "ut_with_legislature"),
    ("08", "Rajasthan", "state"),
    ("09", "Uttar Pradesh", "state"),
    ("10", "Bihar", "state"),
    ("11", "Sikkim", "state"),
    ("12", "Arunachal Pradesh", "state"),
    ("13", "Nagaland", "state"),
    ("14", "Manipur", "state"),
    ("15", "Mizoram", "state"),
    ("16", "Tripura", "state"),
    ("17", "Meghalaya", "state"),
    ("18", "Assam", "state"),
    ("19", "West Bengal", "state"),
    ("20", "Jharkhand", "state"),
    ("21", "Odisha", "state"),
    ("22", "Chhattisgarh", "state"),
    ("23", "Madhya Pradesh", "state"),
    ("24", "Gujarat", "state"),
    ("26", "Dadra & Nagar Haveli and Daman & Diu", "ut_without_legislature"),
    ("27", "Maharashtra", "state"),
    ("29", "Karnataka", "state"),
    ("30", "Goa", "state"),
    ("31", "Lakshadweep", "ut_without_legislature"),
    ("32", "Kerala", "state"),
    ("33", "Tamil Nadu", "state"),
    ("34", "Puducherry", "ut_with_legislature"),
    ("35", "Andaman & Nicobar Islands", "ut_without_legislature"),
    ("36", "Telangana", "state"),
    ("37", "Andhra Pradesh", "state"),
    ("38", "Ladakh", "ut_without_legislature"),
]


def seed_tax_defaults(apps, schema_editor):
    TaxCategory = apps.get_model("tax", "TaxCategory")
    TaxJurisdiction = apps.get_model("tax", "TaxJurisdiction")

    for code, name, desc, treatment in TAX_CATEGORIES:
        TaxCategory.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "description": desc,
                "tax_treatment": treatment,
                "is_active": True,
            },
        )

    for state_code, state_name, jtype in INDIAN_JURISDICTIONS:
        TaxJurisdiction.objects.get_or_create(
            state_code=state_code,
            defaults={
                "country_code": "IN",
                "state_name": state_name,
                "jurisdiction_type": jtype,
                "is_active": True,
            },
        )


def unseed_tax_defaults(apps, schema_editor):
    TaxCategory = apps.get_model("tax", "TaxCategory")
    TaxJurisdiction = apps.get_model("tax", "TaxJurisdiction")
    TaxCategory.objects.filter(code__in=[c for c, _, _, _ in TAX_CATEGORIES]).delete()
    TaxJurisdiction.objects.filter(state_code__in=[s for s, _, _ in INDIAN_JURISDICTIONS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("tax", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_tax_defaults, unseed_tax_defaults),
    ]
