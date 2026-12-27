"""Give an existing shop its Services page, a tidier menu and footer, and its social pages.

Owner 2026-12-28: Home, Services and Top Brands in the menu; Compare Products and Order History
out of the menu and the footer (both pages stay: products link to Compare, the account to orders).
"""

import json
import uuid
from importlib import import_module

from django.db import migrations

from editorial.content_pages import services_values

LEFT_OUT = ("/compare", "/orders")
OFFERED = ("/custom-print", "/b2b")
LABELS = {
    "Instagram": "instagram",
    "YouTube": "youtube",
    "Facebook": "facebook",
    "LinkedIn": "linkedin",
    "X": "x",
}


def link(label, href):
    return {"label": label, "href": href, "description": "", "category": ""}


def item(value):
    return {"type": "item", "value": value, "id": str(uuid.uuid4())}


def group(label, href, children=()):
    value = {**link(label, href), "children": [item(child) for child in children]}
    return {"type": "group", "value": value, "id": str(uuid.uuid4())}


def href_of(entry):
    value = entry.get("value", entry)  # an older list keeps its links without the "item" around
    return value.get("href", "").rstrip("/") or "/"


def tidy(groups, *, footer):
    groups = [
        {
            **entry,
            "value": {
                **entry["value"],
                "children": [
                    child
                    for child in entry["value"].get("children") or []
                    if href_of(child) not in LEFT_OUT
                ],
            },
        }
        for entry in groups
        if href_of(entry) not in LEFT_OUT
    ]
    if not groups:  # the shop shows its standard links
        return groups
    present = {href_of(entry) for entry in groups}
    if "/services" not in present:
        at = next((i for i, entry in enumerate(groups) if href_of(entry) in OFFERED), len(groups))
        groups = [entry for entry in groups if href_of(entry) not in OFFERED]
        children = [
            link("All services", "/services"),
            link("Custom 3D Printing", "/custom-print"),
            link("Corporate Orders", "/b2b"),
        ]
        groups.insert(min(at, len(groups)), group("Services", "/services", children))
    if footer:
        shop = next((entry for entry in groups if href_of(entry) == "/shop"), None)
        if shop:
            children = shop["value"]["children"]
            there = {href_of(child) for child in children}
            if "/" not in there:
                children.insert(0, item(link("Home", "/")))
            if "/brands" not in there:
                children.append(item(link("Top Brands", "/brands")))
        return groups
    if "/" not in present:
        groups.insert(0, group("Home", "/"))
    if "/brands" not in present:
        after = next(i for i, entry in enumerate(groups) if href_of(entry) == "/services")
        groups.insert(after + 1, group("Top Brands", "/brands"))
    return groups


def tidy_links(apps, schema_editor):
    Revision = apps.get_model("wagtailcore", "Revision")
    for home in apps.get_model("editorial", "EditorialHomePage").objects.all():
        for name in ("navigation", "footer"):
            raw = [dict(entry) for entry in getattr(home, name).raw_data]
            setattr(home, name, json.dumps(tidy(raw, footer=name == "footer")))
        home.save(update_fields=["navigation", "footer"])
        # The editor opens the newest revision, and publishing it would bring the old links back.
        revision = Revision.objects.filter(pk=home.latest_revision_id).first()
        if revision:
            for name in ("navigation", "footer"):
                raw = json.loads(revision.content.get(name) or "[]")
                revision.content[name] = json.dumps(tidy(raw, footer=name == "footer"))
            revision.save(update_fields=["content"])


def add_services(apps, schema_editor):
    home = apps.get_model("editorial", "EditorialHomePage").objects.order_by("path").first()
    if home is None:  # a new shop: seed_storefront adds it with the home page
        return
    Page = apps.get_model("wagtailcore", "Page")
    children = Page.objects.filter(path__startswith=home.path, depth=home.depth + 1)
    if children.filter(slug="services").exists():
        return
    add_child = import_module("editorial.migrations.0005_add_policy_and_about_pages").add_child
    add_child(apps, "ServicesPage", parent=home, live=True, **services_values())


def move_social(apps, schema_editor):
    about = apps.get_model("cms", "AboutSettings").objects.order_by("-updated_at").first()
    Settings = apps.get_model("editorial", "SocialSettings")
    links = about.social_links if about and isinstance(about.social_links, list) else []
    values = {
        LABELS[entry["label"]]: entry["href"]
        for entry in links
        if isinstance(entry, dict)
        and entry.get("label") in LABELS
        and str(entry.get("href", "")).startswith("https://")
        and len(entry["href"]) <= 200
    }
    if values and not Settings.objects.exists():
        Settings.objects.create(**values)


class Migration(migrations.Migration):
    dependencies = [
        ("editorial", "0007_services_page_and_social"),
        ("cms", "0002_aboutsettings"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.RunPython(tidy_links, migrations.RunPython.noop),
        migrations.RunPython(add_services, migrations.RunPython.noop),
        migrations.RunPython(move_social, migrations.RunPython.noop),
    ]
