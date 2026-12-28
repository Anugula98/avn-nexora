from typing import Any

from django.db import migrations, models


#: Event: (subject, words) as the code wrote them before and writes them now.
OLD = {
    "order_placed": (
        "AVN Nexora Order {order_number} Placed",
        "Your order {order_number} for INR {total_inr} has been placed.",
    ),
    "order_paid": (
        "Payment Confirmed for Order {order_number}",
        "Payment received for order {order_number} (INR {total_inr}).\n\nSee your "
        "order: {order_link}",
    ),
    "order_shipped": (
        "Order {order_number} Shipped",
        "Your order {order_number} has been shipped. AWB: {awb_number}.\n\nTrack it: "
        "{order_link}",
    ),
    "order_delivered": (
        "Order {order_number} Delivered",
        "Your order {order_number} has been delivered.\n\nSee your order: "
        "{order_link}",
    ),
    "return_approved": (
        "Return Approved for Order {order_number}",
        "Your return request for order {order_number} is approved. Return AWB: "
        "{return_awb}.",
    ),
    "refund_issued": (
        "Refund Issued for Order {order_number}",
        "A refund of INR {refund_amount_inr} has been issued for order "
        "{order_number}.",
    ),
    "invoice_ready": (
        "Invoice Ready for Order {order_number}",
        "Your invoice {invoice_number} for order {order_number} is ready.",
    ),
}
NEW = {
    "order_placed": (
        "We have your order {order_number}",
        "Your order for ₹{total_inr} is placed. We start on it as soon as it is "
        "paid.\n\nSee your order: {order_link}",
    ),
    "order_paid": (
        "Order confirmed: {order_number}",
        "We have received your payment of ₹{total_inr} and your order is confirmed. "
        "We will email you again when it ships.\n\nSee your order: {order_link}",
    ),
    "order_processing": (
        "We are preparing your order {order_number}",
        "Your order is being prepared. The next email has the tracking number.\n\nSee "
        "your order: {order_link}",
    ),
    "order_shipped": (
        "Shipped: your order {order_number}",
        "Your order is with the courier{courier}.\nTracking number (AWB): "
        "{awb_number}\n\nTrack your order: {order_link}",
    ),
    "out_for_delivery": (
        "Arriving today: your order {order_number}",
        "The courier is bringing your order today. Please keep your phone at hand.\n"
        "Tracking number (AWB): {awb_number}\n\nTrack your order: {order_link}",
    ),
    "order_delivered": (
        "Delivered: your order {order_number}",
        "The courier has delivered your order. If anything is missing or damaged, "
        "reply to this email with a photo.\n\nSee your order: {order_link}",
    ),
    "order_cancelled": (
        "Cancelled: your order {order_number}",
        "Your order is cancelled. {refund_note}\n\nSee your order: {order_link}",
    ),
    "payment_expired": (
        "Payment not completed for order {order_number}",
        "We did not receive the payment for this order in time, so we have "
        "cancelled it. If money did leave your account, it is refunded.\n\nStill want "
        "it? Order again in the shop.\n\nGo to the shop: {shop_link}",
    ),
    "return_requested": (
        "Return request received for order {order_number}",
        "We have your return request and will check it. We will email you when it "
        "is decided. Please keep the product and its packing until then.\n\nSee your "
        "order: {order_link}",
    ),
    "return_approved": (
        "Return approved for order {order_number}",
        "Your return is approved and the courier will collect it. Please pack the "
        "product in its original box.\nReturn tracking number (AWB): {return_awb}\n\n"
        "See your order: {order_link}",
    ),
    "return_rejected": (
        "About your return for order {order_number}",
        "We have inspected the product you sent back and cannot accept this return. "
        "Reply to this email if you want to know more or do not agree.\n\nSee your "
        "order: {order_link}",
    ),
    "refund_issued": (
        "Refund of ₹{refund_amount_inr} for order {order_number}",
        "We have refunded ₹{refund_amount_inr} to the payment method you used. Your "
        "bank decides how soon it shows on your statement.\n\nSee your order: "
        "{order_link}",
    ),
    "invoice_ready": (
        "Invoice {invoice_number} for order {order_number}",
        "Your invoice {invoice_number} is attached to this email as a PDF.\n\nSee "
        "your order: {order_link}",
    ),
}


def new_words(apps: Any, schema_editor: Any) -> None:
    """Every email gets a row, so that staff see them all. A text someone wrote stays as it is."""
    template = apps.get_model("notifications", "EmailTemplate")
    for event, (subject, body) in NEW.items():
        row, created = template.objects.get_or_create(
            event_key=event, defaults={"subject_template": subject, "body_template": body}
        )
        if created or event not in OLD:
            continue
        if row.subject_template == OLD[event][0]:
            row.subject_template = subject
        if row.body_template == OLD[event][1]:
            row.body_template = body
        row.save()


def old_words(apps: Any, schema_editor: Any) -> None:
    template = apps.get_model("notifications", "EmailTemplate")
    template.objects.filter(event_key__in=set(NEW) - set(OLD)).delete()
    for event, (subject, body) in OLD.items():
        rows = template.objects.filter(event_key=event)
        rows.filter(subject_template=NEW[event][0]).update(subject_template=subject)
        rows.filter(body_template=NEW[event][1]).update(body_template=body)


class Migration(migrations.Migration):

    dependencies = [
        ("notifications", "0004_order_emails_link_to_the_order"),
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
                ],
                max_length=40,
                unique=True,
            ),
        ),
        migrations.RunPython(new_words, old_words),
    ]
