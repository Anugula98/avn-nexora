# Generated for F1 schema hardening (hand-written: Django's autodetector would drop and
# re-create the column, losing data). See common/migration_utils.py.
import django.db.models.deletion
from django.db import migrations, models

from common.migration_utils import drop_positive_check, int_to_fk_state


class Migration(migrations.Migration):
    dependencies = [
        ("b2b", "0003_organisation_credit_terms_enabled_and_more"),
        ("orders", "0004_f1_foreign_key_constraints"),
    ]

    operations = [
        int_to_fk_state(
            "purchaseorder",
            "order_id",
            "order",
            models.ForeignKey(
                "orders.order",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                null=True,
                blank=True,
                db_constraint=False,
            ),
        ),
        drop_positive_check("b2b_purchaseorder", "order_id"),
    ]
