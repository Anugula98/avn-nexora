# Generated for F1 schema hardening (hand-written: Django's autodetector would drop and
# re-create the column, losing data). See common/migration_utils.py.
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

from common.migration_utils import assert_no_orphans


class Migration(migrations.Migration):
    dependencies = [
        ("returns", "0003_f1_prepare_foreign_keys"),
    ]

    operations = [
        assert_no_orphans(
            "returns",
            [
                ("returnrequest", "order"),
                ("returnrequest", "user"),
                ("warrantyregistration", "order"),
                ("warrantyregistration", "variant"),
            ],
        ),
        migrations.AlterField(
            model_name="returnrequest",
            name="order",
            field=models.ForeignKey(
                "orders.order", on_delete=django.db.models.deletion.PROTECT, related_name="+"
            ),
        ),
        migrations.AlterField(
            model_name="returnrequest",
            name="user",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                null=True,
                blank=True,
            ),
        ),
        migrations.AlterField(
            model_name="warrantyregistration",
            name="order",
            field=models.ForeignKey(
                "orders.order", on_delete=django.db.models.deletion.PROTECT, related_name="+"
            ),
        ),
        migrations.AlterField(
            model_name="warrantyregistration",
            name="variant",
            field=models.ForeignKey(
                "catalog.productvariant",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
            ),
        ),
    ]
