# Generated for F1 schema hardening (hand-written: Django's autodetector would drop and
# re-create the column, losing data). See common/migration_utils.py.
import django.db.models.deletion
from django.db import migrations, models

from common.migration_utils import assert_no_orphans


class Migration(migrations.Migration):
    dependencies = [
        ("manufacturing", "0006_f1_prepare_foreign_keys"),
    ]

    operations = [
        assert_no_orphans("manufacturing", [("printjob", "order")]),
        migrations.AlterField(
            model_name="printjob",
            name="order",
            field=models.ForeignKey(
                "orders.order",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                null=True,
                blank=True,
            ),
        ),
    ]
