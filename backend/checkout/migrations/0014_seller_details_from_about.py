"""The contact details move from the About settings to the seller: one place to edit them."""

import re

from django.db import migrations

PHONE = re.compile(r"^\+?[0-9](?:[ -]?[0-9]){7,14}$")
COMPANY = "AVN Nexora"


def copy_details(apps, schema_editor):
    seller = apps.get_model("checkout", "Seller").objects.filter(is_default=True).first()
    if seller is None:
        return
    about = apps.get_model("cms", "AboutSettings").objects.order_by("-updated_at").first()
    if about is not None:
        phone = about.contact_phone.strip()
        found = {
            "contact_email": about.contact_email.strip(),
            "contact_phone": phone if PHONE.match(phone) else "",
            "city": about.contact_city.strip(),
            "support_hours": about.support_hours.strip(),
        }
        for name, value in found.items():
            if value and not getattr(seller, name):
                setattr(seller, name, value)
    # Customers see the company name, not the owner's own name.
    if not seller.trade_name:
        seller.trade_name = COMPANY
    seller.save()


class Migration(migrations.Migration):
    dependencies = [
        ("checkout", "0013_seller_company_and_bank"),
        ("cms", "0002_aboutsettings"),
    ]

    operations = [migrations.RunPython(copy_details, migrations.RunPython.noop)]
