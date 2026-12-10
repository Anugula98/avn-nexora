# Generated for F1 schema hardening (hand-written: Django's autodetector would drop and
# re-create the column, losing data). See common/migration_utils.py.
import django.db.models.deletion
from django.db import migrations, models

from common.migration_utils import assert_no_orphans


class Migration(migrations.Migration):
    dependencies = [
        ("shipping", "0002_f1_prepare_foreign_keys"),
    ]

    operations = [
        assert_no_orphans("shipping", [("shipment", "order"), ("shipmentitem", "order_line")]),
        migrations.AlterField(
            model_name="shipment",
            name="order",
            field=models.OneToOneField(
                "orders.order", on_delete=django.db.models.deletion.PROTECT, related_name="+"
            ),
        ),
        migrations.AlterField(
            model_name="shipmentitem",
            name="order_line",
            field=models.ForeignKey(
                "orders.orderline", on_delete=django.db.models.deletion.PROTECT, related_name="+"
            ),
        ),
    ]
