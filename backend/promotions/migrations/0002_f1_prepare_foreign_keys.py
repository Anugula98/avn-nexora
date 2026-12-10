# Generated for F1 schema hardening (hand-written: Django's autodetector would drop and
# re-create the column, losing data). See common/migration_utils.py.
import django.db.models.deletion
from django.db import migrations, models

from common.migration_utils import drop_positive_check, int_to_fk_state


class Migration(migrations.Migration):
    dependencies = [
        ("promotions", "0001_initial"),
        ("orders", "0004_f1_foreign_key_constraints"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AlterUniqueTogether(name="couponredemption", unique_together=set())
            ],
        ),
        int_to_fk_state(
            "couponredemption",
            "order_id",
            "order",
            models.ForeignKey(
                "orders.order",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                db_constraint=False,
            ),
        ),
        drop_positive_check("promotions_couponredemption", "order_id"),
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AlterUniqueTogether(
                    name="couponredemption", unique_together={("coupon", "order")}
                )
            ],
        ),
    ]
