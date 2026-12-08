from django.db import migrations

COMPATIBILITY_TYPES = [
    ("compatible_with", "Compatible With", "General bidirectional compatibility", True),
    ("requires", "Requires", "Source product requires target product to operate", False),
    ("replacement_for", "Replacement For", "Source item replaces target component", False),
    ("upgrade_for", "Upgrade For", "Source item upgrades target product or component", False),
    ("accessory_for", "Accessory For", "Source item is an accessory for target product", False),
    ("material_for", "Material For", "Source consumable material works with target printer", False),
    ("optional_for", "Optional For", "Optional add-on for target product", False),
    ("not_compatible_with", "Not Compatible With", "Explicitly incompatible / unsafe pair", True),
]


def seed_compatibility_types(apps, schema_editor):
    CompatibilityType = apps.get_model("catalog", "CompatibilityType")
    ProductCompatibility = apps.get_model("catalog", "ProductCompatibility")

    default_type = None
    for code, name, description, is_symmetric in COMPATIBILITY_TYPES:
        obj, _ = CompatibilityType.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "description": description,
                "is_symmetric": is_symmetric,
                "is_active": True,
            },
        )
        if code == "compatible_with":
            default_type = obj

    if default_type is not None:
        ProductCompatibility.objects.filter(compatibility_type__isnull=True).update(
            compatibility_type=default_type
        )


def unseed_compatibility_types(apps, schema_editor):
    CompatibilityType = apps.get_model("catalog", "CompatibilityType")
    codes = [c for c, _, _, _ in COMPATIBILITY_TYPES]
    CompatibilityType.objects.filter(code__in=codes).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0010_compatibilitytype_variantcompatibility_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_compatibility_types, unseed_compatibility_types),
    ]
