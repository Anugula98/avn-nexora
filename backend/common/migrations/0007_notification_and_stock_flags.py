"""Show the flags that the code reads but nobody could see in Django admin (PROD-108). All off."""

from django.db import migrations

FLAGS = (
    ("bambu_lab_connector", "Optional Bambu Lab printer connector (off by default)"),
    ("sms_notifications", "Also send order messages by SMS (no SMS provider is connected yet)"),
    ("show_low_stock_count", "Show customers how many pieces are left when stock is low"),
)


def seed(apps, schema_editor):
    flag = apps.get_model("common", "FeatureFlag")
    for name, description in FLAGS:
        flag.objects.get_or_create(
            name=name, defaults={"enabled": False, "description": description}
        )


class Migration(migrations.Migration):
    dependencies = [("common", "0006_label_management_flag")]
    # Undoing keeps the rows: staff may have switched one on before this migration.
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
