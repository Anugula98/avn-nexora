from django.db import migrations

# The models drawn by the storefront, and the category that each one was made for.
MODELS = [
    ("printer", "3D printer", "3d-printers"),
    ("spools", "Filament spools", "filaments"),
    ("resin", "Resin bottle", "resins"),
    ("scanner", "3D scanner", "3d-scanners"),
    ("hotend", "Hotend and fan", "spare-parts"),
    ("accessories", "Scraper, hex keys, nozzles", "accessories"),
    ("services", "Printed parts", "3d-printing-services"),
]


def fill(apps, schema_editor):
    Model3D = apps.get_model("catalog", "Model3D")
    Category = apps.get_model("catalog", "Category")
    for built_in, name, slug in MODELS:
        model = Model3D.objects.create(name=name, built_in=built_in)
        Category.objects.filter(slug=slug, model_3d=None).update(model_3d=model)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0016_category_3d_model")]

    # Undoing 0016 removes the table, so there is nothing to undo here.
    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
