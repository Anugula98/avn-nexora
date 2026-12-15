from typing import Any

from django.db import migrations, models


def lower_old_default(apps: Any, schema_editor: Any) -> None:
    """The stored row still holds the old default. A limit someone chose stays as it is."""
    apps.get_model("printing", "PrintingStorageSettings").objects.filter(
        max_file_size_mb=100
    ).update(max_file_size_mb=50)


class Migration(migrations.Migration):
    """3D files: 50 MB instead of 100 (launch gate L-63). Files already accepted are not touched."""

    dependencies = [("printing", "0005_f1_db_constraints")]

    operations = [
        migrations.AlterField(
            model_name="printingstoragesettings",
            name="max_file_size_mb",
            field=models.PositiveIntegerField(default=50),
        ),
        migrations.RunPython(lower_old_default, migrations.RunPython.noop),
    ]
