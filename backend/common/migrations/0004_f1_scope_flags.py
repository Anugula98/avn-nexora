"""F1 scope decision: seed the flags that hide API surfaces with no consumer (default off)."""

from django.db import migrations

FLAGS = (
    ("media_master_api", "Media Master HTTP API (Django admin screens stay available)"),
    ("fx_exchange_rates_api", "Exchange-rate admin API (no price calculation reads FX yet)"),
)


def seed(apps, schema_editor):
    FeatureFlag = apps.get_model("common", "FeatureFlag")
    for name, description in FLAGS:
        FeatureFlag.objects.get_or_create(
            name=name, defaults={"enabled": False, "description": description}
        )


def unseed(apps, schema_editor):
    apps.get_model("common", "FeatureFlag").objects.filter(name__in=[n for n, _ in FLAGS]).delete()


class Migration(migrations.Migration):
    dependencies = [("common", "0003_deadlettertask")]
    operations = [migrations.RunPython(seed, unseed)]
