from __future__ import annotations

from django.db import migrations


def seed_bambu_lab_h2d(apps, schema_editor) -> None:
    printer_model = apps.get_model("manufacturing", "Printer")
    printer_model.objects.get_or_create(
        name="Bambu Lab H2D",
        defaults={
            "model_name": "Bambu Lab H2D",
            "build_volume_x_mm": 0,
            "build_volume_y_mm": 0,
            "build_volume_z_mm": 0,
            "nozzle_sizes_mm": [],
            "supported_materials": [],
            "status": "offline",
            "notes": "Specification values must be entered by an admin.",
            "is_active": True,
        },
    )


def unseed_bambu_lab_h2d(apps, schema_editor) -> None:
    printer_model = apps.get_model("manufacturing", "Printer")
    printer_model.objects.filter(name="Bambu Lab H2D").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("manufacturing", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_bambu_lab_h2d, unseed_bambu_lab_h2d),
    ]
