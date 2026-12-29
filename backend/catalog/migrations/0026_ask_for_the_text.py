"""Turn on the text box for the products whose description asked for a WhatsApp message instead."""

from django.db import migrations

PRODUCTS = {
    "personalised-bookmark": ("Name on the bookmark", 12),
    "couple-initials-stand": ("Two initials, such as A and R", 10),
    "desk-name-plate": ("Name or job title", 40),
    "two-name-flip-sign": ("Two names, up to 8 letters each", 24),
}
BEFORE = [
    "Send us the text on WhatsApp after you order.",
    "Send us the letters on WhatsApp after you order.",
    "Send us the names on WhatsApp after you order.",
]
AFTER = "Write it in the box before you add it to your cart."


def ask(apps, schema_editor):
    for product in apps.get_model("catalog", "Product").objects.filter(
        slug__in=PRODUCTS, personal_text_label=""
    ):
        product.personal_text_label, product.personal_text_max = PRODUCTS[product.slug]
        for text in BEFORE:
            product.description = product.description.replace(text, AFTER)
        product.save(update_fields=["personal_text_label", "personal_text_max", "description"])


class Migration(migrations.Migration):
    dependencies = [("catalog", "0025_personal_text")]
    operations = [migrations.RunPython(ask, migrations.RunPython.noop)]
