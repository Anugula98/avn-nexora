# Generated for F1 schema hardening (hand-written: Django's autodetector would drop and
# re-create the column, losing data). See common/migration_utils.py.
import django.db.models.deletion
from django.db import migrations, models

from common.migration_utils import drop_positive_check, int_to_fk_state


class Migration(migrations.Migration):
    dependencies = [
        ("shipping", "0001_initial"),
        ("orders", "0004_f1_foreign_key_constraints"),
    ]

    operations = [
        int_to_fk_state(
            "shipment",
            "order_id",
            "order",
            models.OneToOneField(
                "orders.order",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                db_constraint=False,
            ),
        ),
        drop_positive_check("shipping_shipment", "order_id"),
        int_to_fk_state(
            "shipmentitem",
            "order_line_id",
            "order_line",
            models.ForeignKey(
                "orders.orderline",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                db_constraint=False,
                db_index=False,
            ),
        ),
        drop_positive_check("shipping_shipmentitem", "order_line_id"),
    ]
