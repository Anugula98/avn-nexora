from django.db import migrations

ATTRIBUTE_GROUPS = [
    ("general-information", "General Information", 10),
    ("technical-specifications", "Technical Specifications", 20),
    ("physical-dimensions", "Physical Dimensions", 30),
    ("material-properties", "Material Properties", 40),
    ("printing-performance", "Printing Performance", 50),
    ("temperature-specifications", "Temperature Specifications", 60),
    ("connectivity", "Connectivity", 70),
    ("compatibility", "Compatibility", 80),
    ("electrical-specifications", "Electrical Specifications", 90),
    ("safety-and-compliance", "Safety and Compliance", 100),
    ("packaging", "Packaging", 110),
    ("warranty-and-support", "Warranty and Support", 120),
    ("personalisation", "Personalisation", 130),
    ("manufacturing", "Manufacturing", 140),
    ("service-specifications", "Service Specifications", 150),
]


def seed_attribute_groups(apps, schema_editor):
    AttributeGroup = apps.get_model("catalog", "AttributeGroup")
    AttributeDefinition = apps.get_model("catalog", "AttributeDefinition")
    ProductTypeAttribute = apps.get_model("catalog", "ProductTypeAttribute")

    for code, name, position in ATTRIBUTE_GROUPS:
        AttributeGroup.objects.get_or_create(
            code=code,
            defaults={"name": name, "position": position, "is_active": True},
        )

    for definition in AttributeDefinition.objects.exclude(product_type=""):
        ProductTypeAttribute.objects.get_or_create(
            product_type=definition.product_type,
            attribute=definition,
            defaults={
                "is_required": False,
                "position": definition.position or definition.sort_order or 0,
                "is_active": True,
            },
        )


def unseed_attribute_groups(apps, schema_editor):
    AttributeGroup = apps.get_model("catalog", "AttributeGroup")
    codes = [code for code, _, _ in ATTRIBUTE_GROUPS]
    AttributeGroup.objects.filter(code__in=codes).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0008_attributegroup_alter_attributedefinition_options_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_attribute_groups, unseed_attribute_groups),
    ]
