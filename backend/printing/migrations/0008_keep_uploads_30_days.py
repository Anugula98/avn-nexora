from typing import Any

from django.db import migrations, models


def lower_old_default(apps: Any, schema_editor: Any) -> None:
    """The stored row still holds the old default. A period someone chose stays as it is."""
    apps.get_model("printing", "PrintingStorageSettings").objects.filter(
        completed_upload_retention_days=90
    ).update(completed_upload_retention_days=30)


class Migration(migrations.Migration):
    """Uploaded 3D files: keep 30 days by default (owner, 2026-12-16).

    Files already uploaded keep their date.
    """

    dependencies = [("printing", "0007_3d_file_limit_10_mb")]

    operations = [
        migrations.AlterField(
            model_name="printingstoragesettings",
            name="completed_upload_retention_days",
            field=models.PositiveIntegerField(default=30),
        ),
        migrations.RunPython(lower_old_default, migrations.RunPython.noop),
    ]
