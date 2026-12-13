"""P1.1 Step 3 of 3: required, and one number series per seller, year and document."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("invoices", "0007_backfill_seller")]

    operations = [
        migrations.AlterField(
            "invoice",
            "seller",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="checkout.seller",
            ),
        ),
        migrations.AlterField(
            "invoicecounter",
            "seller",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="checkout.seller",
            ),
        ),
        migrations.AlterUniqueTogether(
            name="invoicecounter",
            unique_together={("seller", "financial_year", "doc_type")},
        ),
    ]
