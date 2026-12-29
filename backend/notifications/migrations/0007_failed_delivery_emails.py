from typing import Any

from django.db import migrations, models

#: Event: (subject, words).
NEW = {
    "delivery_failed": (
        "The courier could not deliver your order {order_number}",
        "The courier tried to deliver your order and could not.{courier_note}\n\n"
        "Please check the address below. Is it wrong, or have you changed your phone number? "
        "Reply to this email today, so that we can tell the courier before the next attempt.\n"
        "Tracking number (AWB): {awb_number}\n\nTrack your order: {order_link}",
    ),
    "delivery_failed_alert": (
        "Delivery failed: order {order_number}",
        "The courier{courier} could not deliver this order.{courier_note}\n"
        "Tracking number (AWB): {awb_number}\n\n"
        "Customer: {customer_name}\nPhone: {customer_phone}\nEmail: {customer_email}\n\n"
        "Call the customer, check the address and the phone number, and tell the courier. After "
        "a few failed attempts the parcel comes back to you.\n\nOpen the order: {admin_link}",
    ),
}


def new_words(apps: Any, schema_editor: Any) -> None:
    """Every email gets a row, so that staff see them all."""
    template = apps.get_model("notifications", "EmailTemplate")
    for event, (subject, body) in NEW.items():
        template.objects.get_or_create(
            event_key=event, defaults={"subject_template": subject, "body_template": body}
        )


def no_words(apps: Any, schema_editor: Any) -> None:
    apps.get_model("notifications", "EmailTemplate").objects.filter(event_key__in=NEW).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("notifications", "0006_reminder_emails"),
    ]

    operations = [
        migrations.AlterField(
            model_name="emailtemplate",
            name="event_key",
            field=models.CharField(
                choices=[
                    ("order_placed", "Order Placed"),
                    ("order_paid", "Order Paid"),
                    ("order_processing", "Order Being Prepared"),
                    ("order_shipped", "Order Shipped"),
                    ("out_for_delivery", "Out for Delivery"),
                    ("order_delivered", "Order Delivered"),
                    ("order_cancelled", "Order Cancelled"),
                    ("payment_expired", "Payment Not Completed"),
                    ("return_requested", "Return Requested"),
                    ("return_approved", "Return Approved"),
                    ("return_rejected", "Return Not Accepted"),
                    ("refund_issued", "Refund Issued"),
                    ("invoice_ready", "Invoice Ready"),
                    ("delivery_delayed", "Delivery Delayed"),
                    ("review_request", "Review Request"),
                    ("cart_reminder", "Cart Reminder"),
                    ("quote_expiring", "Quote Expiring Soon"),
                    ("welcome", "Welcome"),
                    ("order_alert", "New Order (to the shop)"),
                    ("delivery_failed", "Delivery Attempt Failed"),
                    ("delivery_failed_alert", "Delivery Attempt Failed (to the shop)"),
                ],
                max_length=40,
                unique=True,
            ),
        ),
        migrations.RunPython(new_words, no_words),
    ]
