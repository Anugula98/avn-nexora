# Generated for F1 schema hardening (hand-written: Django's autodetector would drop and
# re-create the column, losing data). See common/migration_utils.py.
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

from common.migration_utils import drop_positive_check, int_to_fk_state


class Migration(migrations.Migration):
    dependencies = [
        ("returns", "0002_alter_returnpolicysettings_eligible_product_types"),
        ("orders", "0004_f1_foreign_key_constraints"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("catalog", "0012_product_key_features"),
    ]

    operations = [
        int_to_fk_state(
            "returnrequest",
            "order_id",
            "order",
            models.ForeignKey(
                "orders.order",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                db_constraint=False,
            ),
        ),
        drop_positive_check("returns_returnrequest", "order_id"),
        int_to_fk_state(
            "returnrequest",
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
        drop_positive_check("returns_returnrequest", "user_id"),
        int_to_fk_state(
            "warrantyregistration",
            "order_id",
            "order",
            models.ForeignKey(
                "orders.order",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                db_constraint=False,
            ),
        ),
        drop_positive_check("returns_warrantyregistration", "order_id"),
        int_to_fk_state(
            "warrantyregistration",
            "variant_id",
            "variant",
            models.ForeignKey(
                "catalog.productvariant",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                db_constraint=False,
            ),
        ),
        drop_positive_check("returns_warrantyregistration", "variant_id"),
    ]
