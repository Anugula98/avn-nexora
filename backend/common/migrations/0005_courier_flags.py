"""Seed the flags that choose the courier. The owner starts with Delhivery (2026-12-15)."""

from django.db import migrations

FLAGS = (
    ("courier_delhivery", True, "Send new shipments with Delhivery (used first when both are on)"),
    ("courier_shiprocket", False, "Send new shipments with Shiprocket (when Delhivery is off)"),
)


def seed(apps, schema_editor):
    FeatureFlag = apps.get_model("common", "FeatureFlag")
    for name, enabled, description in FLAGS:
        FeatureFlag.objects.get_or_create(
            name=name, defaults={"enabled": enabled, "description": description}
        )


def unseed(apps, schema_editor):
    names = [name for name, _, _ in FLAGS]
    apps.get_model("common", "FeatureFlag").objects.filter(name__in=names).delete()


class Migration(migrations.Migration):
    dependencies = [("common", "0004_f1_scope_flags")]
    operations = [migrations.RunPython(seed, unseed)]
