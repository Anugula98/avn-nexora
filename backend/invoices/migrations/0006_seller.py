"""P1.1 Invoices and number series belong to a seller. Step 1 of 3."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("invoices", "0005_f1_credit_note_total_cap_trigger"), ("orders", "0008_order_seller_required")]

    operations = [
        migrations.AddField(
            "invoice",
            "seller",
            models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="checkout.seller",
            ),
        ),
        migrations.AddField(
            "invoicecounter",
            "seller",
            models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="checkout.seller",
            ),
        ),
    ]
