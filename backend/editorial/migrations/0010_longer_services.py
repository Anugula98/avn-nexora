"""Give an untouched Services page its longer texts. A page that staff have edited stays as it is."""

from django.db import migrations

from editorial.content_pages import services_values

FIRST_TITLES = [
    "Custom 3D printing",
    "Prototypes",
    "Small batches",
    "Models and miniatures",
    "Resin printing (SLA)",
    "3D scanning",
    "3D design",
    "Architectural models",
]


def lengthen(apps, schema_editor):
    for page in apps.get_model("editorial", "ServicesPage").objects.filter(
        latest_revision__isnull=True  # the editor saves a revision with every change
    ):
        rows = [dict(row) for row in page.services.raw_data]
        if [row["value"]["title"] for row in rows] != FIRST_TITLES:
            continue
        page.services = services_values()["services"]
        page.save(update_fields=["services"])


class Migration(migrations.Migration):
    dependencies = [("editorial", "0009_service_sections")]
    operations = [migrations.RunPython(lengthen, migrations.RunPython.noop)]
