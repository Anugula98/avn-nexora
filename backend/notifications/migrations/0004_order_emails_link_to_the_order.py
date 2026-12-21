from typing import Any

from django.db import migrations

# Event: (old body, new body). Subjects stay the same.
TEXTS = {
    "order_paid": (
        "Payment received for order {order_number} (INR {total_inr}).",
        "Payment received for order {order_number} (INR {total_inr}).\n\nSee your order: {order_link}",
    ),
    "order_shipped": (
        "Your order {order_number} has been shipped. AWB: {awb_number}.",
        "Your order {order_number} has been shipped. AWB: {awb_number}.\n\nTrack it: {order_link}",
    ),
    "order_delivered": (
        "Your order {order_number} has been delivered.",
        "Your order {order_number} has been delivered.\n\nSee your order: {order_link}",
    ),
}


def add_link(apps: Any, schema_editor: Any) -> None:
    """Order emails link to the order (owner 2026-12-22). A text someone wrote stays as it is."""
    template = apps.get_model("notifications", "EmailTemplate")
    for event, (old, new) in TEXTS.items():
        template.objects.filter(event_key=event, body_template=old).update(body_template=new)


def remove_link(apps: Any, schema_editor: Any) -> None:
    template = apps.get_model("notifications", "EmailTemplate")
    for event, (old, new) in TEXTS.items():
        template.objects.filter(event_key=event, body_template=new).update(body_template=old)


class Migration(migrations.Migration):
    dependencies = [("notifications", "0003_resend_order_emails")]

    operations = [migrations.RunPython(add_link, remove_link)]
