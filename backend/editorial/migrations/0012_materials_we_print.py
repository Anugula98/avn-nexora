"""The Services page named ABS and TPU, which the custom print form does not offer.

A list that staff have changed stays as it is.
"""

from django.db import migrations

OLD = ["PLA", "PETG", "ABS", "TPU"]
NEW = ["PLA+", "PETG"]


def _names(materials):
    # A list block stores each entry as {"type": "item", "value": …}; older rows are plain texts.
    return [entry["value"] if isinstance(entry, dict) else entry for entry in materials or []]


def correct(apps, schema_editor):
    for page in apps.get_model("editorial", "ServicesPage").objects.filter(
        latest_revision__isnull=True  # the editor saves a revision with every change
    ):
        rows = [dict(row) for row in page.services.raw_data]
        changed = False
        for row in rows:
            if _names(row["value"].get("materials")) == OLD:
                row["value"] = {**row["value"], "materials": NEW}
                changed = True
        if changed:
            page.services = rows
            page.save(update_fields=["services"])


class Migration(migrations.Migration):
    dependencies = [("editorial", "0011_service_active_and_more_photos")]
    operations = [migrations.RunPython(correct, migrations.RunPython.noop)]
