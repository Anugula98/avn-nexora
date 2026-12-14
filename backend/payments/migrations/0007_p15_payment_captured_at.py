"""P1.5: when the money arrived, so a payment lands in the right accounting period."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("payments", "0006_l29_refund_status"),
    ]

    operations = [
        migrations.AddField(
            model_name="payment",
            name="captured_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
