"""P1.1 SellerSettings becomes Seller, with the details a legal entity needs."""

import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("checkout", "0005_f1_db_constraints")]

    operations = [
        migrations.RenameModel("SellerSettings", "Seller"),
        migrations.AddField(
            "seller", "trade_name", models.CharField(blank=True, default="", max_length=200)
        ),
        migrations.AddField(
            "seller",
            "pan",
            models.CharField(
                blank=True,
                default="",
                max_length=10,
                validators=[
                    django.core.validators.RegexValidator(
                        "^[A-Z]{5}[0-9]{4}[A-Z]$", "Enter a PAN such as ABCDE1234F."
                    )
                ],
            ),
        ),
        migrations.AddField(
            "seller", "invoice_prefix", models.CharField(default="AVN-INV", max_length=20)
        ),
        migrations.AddField(
            "seller", "credit_note_prefix", models.CharField(default="AVN-CN", max_length=20)
        ),
        migrations.AddField("seller", "is_default", models.BooleanField(default=False)),
    ]
