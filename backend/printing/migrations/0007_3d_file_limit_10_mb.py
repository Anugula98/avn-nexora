from typing import Any

from django.db import migrations, models


def lower_old_default(apps: Any, schema_editor: Any) -> None:
    """The stored row still holds the old default. A limit someone chose stays as it is."""
    apps.get_model("printing", "PrintingStorageSettings").objects.filter(
        max_file_size_mb=50
    ).update(max_file_size_mb=10)


class Migration(migrations.Migration):
    """3D files: 10 MB, as much as our Cloudinary account takes (launch gate L-51).

    Files already accepted are not touched.
    """

    dependencies = [("printing", "0006_lower_3d_file_limit")]

    operations = [
        migrations.AlterField(
            model_name="printingstoragesettings",
            name="max_file_size_mb",
            field=models.PositiveIntegerField(default=10),
        ),
        migrations.RunPython(lower_old_default, migrations.RunPython.noop),
    ]
