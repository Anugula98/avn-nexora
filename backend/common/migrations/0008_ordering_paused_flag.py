"""Add the switch that pauses ordering in the shop to Django admin. Off."""

from django.db import migrations

NAME = "ordering_paused"
DESCRIPTION = "Pause ordering: customers can look around but not buy. Signed-in staff can still order"


def seed(apps, schema_editor):
    apps.get_model("common", "FeatureFlag").objects.get_or_create(
        name=NAME, defaults={"enabled": False, "description": DESCRIPTION}
    )


class Migration(migrations.Migration):
    dependencies = [("common", "0007_notification_and_stock_flags")]
    # Undoing keeps the row: staff may have switched it on.
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
