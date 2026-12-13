"""P1.1 Step 2 of 3: existing orders get the default seller."""

from django.db import migrations


def backfill(apps, schema_editor):
    Order = apps.get_model("orders", "Order")
    Seller = apps.get_model("checkout", "Seller")
    orders = Order.objects.filter(seller=None)
    if not orders.exists():
        return
    seller = Seller.objects.filter(is_default=True).first()
    if seller is None:
        seller = Seller.objects.create(is_default=True)
    orders.update(seller=seller)


class Migration(migrations.Migration):
    dependencies = [("orders", "0006_order_seller")]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
