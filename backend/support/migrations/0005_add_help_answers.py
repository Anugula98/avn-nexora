"""Starting questions and answers for the Support page.

Every answer is hidden (is_published=False) until staff have read it and switched it on in Wagtail.
"""

from django.db import migrations

CHECK = "Starting text from the page design. Check it, then switch on “Show in the shop”."
TOPICS = [
    ("Orders and delivery", "delivery", "order", [
        ("How much does delivery cost?", "delivery-cost",
         "Delivery starts at ₹99 for one spool. You see the exact charge at checkout, after you "
         "enter your PIN code and before you pay.",
         "₹99 is today's charge for 1 kg. Change this answer when the delivery prices change."),
        ("Can I order without an account?", "order-without-account",
         "Yes. Enter your email, phone and address at checkout. With an account you can also save "
         "addresses and see past orders.", ""),
        ("Where is my order?", "where-is-my-order",
         "Sign in and open Order History to see its status.",
         "Guests use Track Order with their tracking code; you may want to add that."),
    ]),
    ("Payments and invoices", "payment", "order", [
        ("How can I pay?", "how-can-i-pay",
         "By UPI, card, net banking or wallet, through Razorpay.", ""),
        ("Can I get a GST invoice?", "gst-invoice",
         "Yes. Register your business and its GSTIN on the Corporate Orders page before you order.",
         "NOT TRUE until the shop is registered for GST. Keep it hidden until then."),
    ]),
    ("Custom 3D printing", "print", "custom_print", [
        ("Which 3D files can I send?", "which-3d-files",
         "STL, 3MF and OBJ files open in the 3D preview. You can also send STEP files, which our "
         "engineers check by hand.", ""),
        ("When do I pay for a custom print?", "when-pay-custom-print",
         "After you accept our quotation. Asking for a price is free.", ""),
    ]),
    ("Filament and printing", "filament", "technical", [
        ("What temperature should I print at?", "print-temperature",
         "PLA+ prints at 200–220 °C with the bed at 40–60 °C. TPU 95A prints at 210–240 °C with "
         "the bed at 35–55 °C. Every product page lists its settings, with a button to copy them.",
         "Compare the temperatures with your product pages."),
        ("Will it work in my Bambu Lab AMS?", "bambu-lab-ams",
         "PLA+ and PLA Matte work with all AMS units. Feed TPU 95A from a spool holder instead. "
         "Check the product page for other filaments.", "Compare with your product pages."),
        ("My filament pops or strings. What can I do?", "filament-pops-or-strings",
         "It has probably taken in moisture. Dry the spool, then store it sealed with desiccant.",
         ""),
    ]),
    ("Returns", "return", "return", [
        ("How do I return something?", "how-to-return",
         "Sign in, open Returns in your account and choose the order. Our Returns policy lists "
         "what can be sent back and by when.",
         "Publish the Returns policy first: this answer points to it."),
    ]),
]


def add_answers(apps, schema_editor):
    HelpTopic = apps.get_model("support", "HelpTopic")
    HelpArticle = apps.get_model("support", "HelpArticle")
    for place, (name, icon, category, answers) in enumerate(TOPICS, start=1):
        topic, _ = HelpTopic.objects.get_or_create(
            name=name, defaults={"icon": icon, "position": place * 10}
        )
        for order, (title, slug, body, note) in enumerate(answers, start=1):
            HelpArticle.objects.get_or_create(
                slug=slug,
                defaults={
                    "title": title, "body": body, "category": category, "topic": topic,
                    "position": order * 10, "is_faq": True, "is_published": False,
                    "review_note": f"{CHECK} {note}".strip(),
                },
            )


class Migration(migrations.Migration):
    dependencies = [("support", "0004_helptopic_helparticle_position_and_more")]

    operations = [migrations.RunPython(add_answers, migrations.RunPython.noop)]
