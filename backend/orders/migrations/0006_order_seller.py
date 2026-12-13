"""P1.1 Orders belong to a seller. Step 1 of 3: nullable column."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0005_f1_db_constraints"), ("checkout", "0008_seller_constraints")]

    operations = [
        migrations.AddField(
            "order",
            "seller",
            models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="checkout.seller",
            ),
        ),
    ]
