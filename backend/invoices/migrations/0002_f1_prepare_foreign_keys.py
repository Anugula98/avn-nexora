# Generated for F1 schema hardening (hand-written: Django's autodetector would drop and
# re-create the column, losing data). See common/migration_utils.py.
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

from common.migration_utils import drop_positive_check, int_to_fk_state


class Migration(migrations.Migration):
    dependencies = [
        ("invoices", "0001_initial"),
        ("orders", "0004_f1_foreign_key_constraints"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        int_to_fk_state(
            "invoice",
            "order_id",
            "order",
            models.OneToOneField(
                "orders.order",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                db_constraint=False,
            ),
        ),
        drop_positive_check("invoices_invoice", "order_id"),
        int_to_fk_state(
            "invoice",
            "user_id",
            "user",
            models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                null=True,
                blank=True,
                db_constraint=False,
            ),
        ),
        drop_positive_check("invoices_invoice", "user_id"),
        int_to_fk_state(
            "creditnote",
            "order_id",
            "order",
            models.ForeignKey(
                "orders.order",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                db_constraint=False,
            ),
        ),
        drop_positive_check("invoices_creditnote", "order_id"),
    ]
