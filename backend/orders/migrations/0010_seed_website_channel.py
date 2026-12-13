"""P1.2 Step 2 of 3: the website channel, given to every existing order."""

from django.db import migrations


def seed(apps, schema_editor):
    SalesChannel = apps.get_model("orders", "SalesChannel")
    Order = apps.get_model("orders", "Order")
    website, _ = SalesChannel.objects.get_or_create(
        code="website", defaults={"name": "Website", "type": "web"}
    )
    Order.objects.filter(channel=None).update(channel=website)


class Migration(migrations.Migration):
    dependencies = [("orders", "0009_sales_channel")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
