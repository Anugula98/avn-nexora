"""P1.5: fill captured_at for payments already taken.

The order was marked paid in the same transaction, so its history has the time. A payment without
one (it arrived after the order was cancelled) keeps the time the payment was started.
"""

from django.db import migrations
from django.db.models import F, OuterRef, Subquery
from django.db.models.functions import Coalesce


def backfill(apps, schema_editor):
    Payment = apps.get_model("payments", "Payment")
    History = apps.get_model("orders", "OrderStatusHistory")
    paid = History.objects.filter(order_id=OuterRef("order_id"), to_status="paid").order_by("id")
    Payment.objects.filter(
        status__in=("captured", "partially_refunded", "refunded"), captured_at__isnull=True
    ).update(captured_at=Coalesce(Subquery(paid.values("created_at")[:1]), F("created_at")))


class Migration(migrations.Migration):
    dependencies = [
        ("payments", "0007_p15_payment_captured_at"),
        ("orders", "0001_initial"),
    ]

    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
