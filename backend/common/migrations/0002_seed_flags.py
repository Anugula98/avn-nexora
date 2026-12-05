from django.db import migrations


def seed_feature_flags(apps, schema_editor):
    FeatureFlag = apps.get_model("common", "FeatureFlag")
    flags = [
        ("slicer_auto_quote", "Automated slicer-based instant quotation"),
        ("image_to_3d", "AI image-to-3D model generation"),
        ("digital_marketplace", "Digital 3D model marketplace"),
        ("multi_vendor", "Multi-vendor marketplace support"),
        ("mfa_required", "Require TOTP MFA for user accounts"),
    ]
    for name, description in flags:
        FeatureFlag.objects.get_or_create(
            name=name,
            defaults={"enabled": False, "description": description},
        )


def unseed_feature_flags(apps, schema_editor):
    FeatureFlag = apps.get_model("common", "FeatureFlag")
    FeatureFlag.objects.filter(
        name__in=[
            "slicer_auto_quote",
            "image_to_3d",
            "digital_marketplace",
            "multi_vendor",
            "mfa_required",
        ]
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("common", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_feature_flags, reverse_code=unseed_feature_flags),
    ]
