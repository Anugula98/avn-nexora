"""P1.1 Step 3 of 3: every order has a seller."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0007_backfill_order_seller")]

    operations = [
        migrations.AlterField(
            "order",
            "seller",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="checkout.seller",
            ),
        ),
    ]
