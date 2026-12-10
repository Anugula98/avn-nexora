# Generated for F1 schema hardening (hand-written: Django's autodetector would drop and
# re-create the column, losing data). See common/migration_utils.py.
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

from common.migration_utils import drop_positive_check, int_to_fk_state


def fix_order_data(apps, schema_editor):
    OrderLine = apps.get_model("orders", "OrderLine")
    Order = apps.get_model("orders", "Order")
    OrderAddress = apps.get_model("orders", "OrderAddress")
    # Quote orders used variant_id=0 as "no catalogue item"; NULL is the honest value.
    OrderLine.objects.filter(variant_id=0).update(variant_id=None)
    # Snapshot the buyer's name so the order stays readable if the account is deleted.
    for addr in OrderAddress.objects.all().only("order_id", "recipient_name"):
        Order.objects.filter(pk=addr.order_id, customer_name="").update(
            customer_name=addr.recipient_name[:150]
        )


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0002_order_ord_user_created_idx_and_more"),
        ("catalog", "0012_product_key_features"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.RemoveIndex(model_name="order", name="ord_user_created_idx")
            ],
        ),
        int_to_fk_state(
            "order",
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
        drop_positive_check("orders_order", "user_id"),
        int_to_fk_state(
            "orderline",
            "variant_id",
            "variant",
            models.ForeignKey(
                "catalog.productvariant",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                db_constraint=False,
            ),
        ),
        drop_positive_check("orders_orderline", "variant_id"),
        migrations.AlterField(
            model_name="orderline",
            name="variant",
            field=models.ForeignKey(
                "catalog.productvariant",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                null=True,
                blank=True,
                db_constraint=False,
            ),
        ),
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AddIndex(
                    model_name="order",
                    index=models.Index(fields=["user", "-created_at"], name="ord_user_created_idx"),
                )
            ],
        ),
        migrations.AddField(
            model_name="order",
            name="customer_name",
            field=models.CharField(blank=True, default="", max_length=150),
        ),
        migrations.RunPython(fix_order_data, migrations.RunPython.noop),
    ]
