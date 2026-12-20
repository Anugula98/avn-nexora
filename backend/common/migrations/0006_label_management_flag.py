"""Seed the flag that hides the label API until staff are ready (ABMS phase L1)."""

from django.db import migrations

NAME = "label_management"
DESCRIPTION = "Staff API for barcodes and label printing (off until staff use it)"


def seed(apps, schema_editor):
    apps.get_model("common", "FeatureFlag").objects.get_or_create(
        name=NAME, defaults={"enabled": False, "description": DESCRIPTION}
    )


def unseed(apps, schema_editor):
    apps.get_model("common", "FeatureFlag").objects.filter(name=NAME).delete()


class Migration(migrations.Migration):
    dependencies = [("common", "0005_courier_flags")]
    operations = [migrations.RunPython(seed, unseed)]
