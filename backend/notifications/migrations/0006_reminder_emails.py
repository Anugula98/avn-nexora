from typing import Any

from django.db import migrations, models


#: Event: (subject, words).
NEW = {
    "delivery_delayed": (
        "Your order {order_number} is running late",
        "We are sorry: your order should have reached you by {expected_date} and is "
        "taking longer. You do not have to do anything. Reply to this email if you "
        "need it by a certain day.\n\nTrack your order: {order_link}",
    ),
    "review_request": (
        "How is your order from {shop_name}?",
        "You have had your order for a few days now. Would you tell other customers "
        "how it is? A sentence or two helps them choose.\n\n{review_links}\n\nIs "
        "something wrong with it? Reply to this email and we will help.",
    ),
    "cart_reminder": (
        "You left something in your cart",
        "These are still in your cart:\n\n{cart_items}\n\nWe cannot keep them aside, so "
        "they may sell out.\n\nGo to your cart: {cart_link}",
    ),
    "quote_expiring": (
        "Your quote {quote_number} ends soon",
        "Your custom print quote {quote_number} for ₹{total_inr} is valid until "
        "{valid_until}. After that we have to work out the price again.\n\nSee your "
        "quote: {quote_link}",
    ),
    "welcome": (
        "Welcome to {shop_name}",
        "Your email address is confirmed and your account is ready. You can follow "
        "your orders, save products for later and ask for a quote for your own 3D "
        "model.\n\nGo to the shop: {shop_link}",
    ),
    "order_alert": (
        "New order {order_number}: ₹{total_inr}",
        "Customer: {customer_name}\nEmail: {customer_email}\n\nOpen the order: "
        "{admin_link}",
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
        ("notifications", "0005_designed_emails"),
    ]

    operations = [
        migrations.CreateModel(
            name="EmailOptOut",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("email", models.EmailField(max_length=254, unique=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "verbose_name": "unsubscribed address",
                "verbose_name_plural": "unsubscribed addresses",
                "ordering": ["-created_at"],
            },
        ),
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
                ],
                max_length=40,
                unique=True,
            ),
        ),
        migrations.RunPython(new_words, no_words),
    ]
