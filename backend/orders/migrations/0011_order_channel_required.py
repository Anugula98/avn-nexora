"""P1.2 Step 3 of 3: every order has a channel."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0010_seed_website_channel")]

    operations = [
        migrations.AlterField(
            "order",
            "channel",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="orders.saleschannel",
            ),
        ),
    ]
