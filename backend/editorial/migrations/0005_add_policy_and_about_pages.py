"""Give an existing shop its policy pages (drafts) and its About page in Wagtail.

A policy text that is already in Django admin (cms.Page) is copied, and it is live only if it was
published there. A policy without a text gets headings only. Nothing existing is changed or removed.
"""

import uuid

from django.db import migrations
from django.utils import timezone
from wagtail.models import Page as WagtailPage

from editorial.content_pages import POLICIES, about_values, headings_html, text_to_html


def add_child(apps, model_name, **values):
    """Page.add_child for the frozen models of a migration."""
    Page = apps.get_model("wagtailcore", "Page")
    ContentType = apps.get_model("contenttypes", "ContentType")
    parent = values.pop("parent")
    steplen = WagtailPage.steplen
    last = (
        Page.objects.filter(path__startswith=parent.path, depth=parent.depth + 1)
        .order_by("path")
        .last()
    )
    step = WagtailPage._str2int(last.path[-steplen:]) + 1 if last else 1
    content_type, _ = ContentType.objects.get_or_create(
        app_label="editorial", model=model_name.lower()
    )
    live = values.pop("live")
    now = timezone.now()
    page = apps.get_model("editorial", model_name)(
        path=WagtailPage._get_path(parent.path, parent.depth + 1, step),
        depth=parent.depth + 1,
        numchild=0,
        url_path=f"{parent.url_path}{values['slug']}/",
        content_type=content_type,
        locale_id=parent.locale_id,
        translation_key=uuid.uuid4(),
        draft_title=values["title"],
        live=live,
        has_unpublished_changes=not live,
        first_published_at=now if live else None,
        last_published_at=now if live else None,
        **values,
    )
    page.save()
    # `numchild` is counted, so that running this twice cannot make it wrong.
    parent.numchild = Page.objects.filter(
        path__startswith=parent.path, depth=parent.depth + 1
    ).count()
    Page.objects.filter(pk=parent.pk).update(numchild=parent.numchild)


def add_pages(apps, schema_editor):
    home = apps.get_model("editorial", "EditorialHomePage").objects.order_by("path").first()
    if home is None:  # a new shop: seed_storefront adds them with the home page
        return
    Page = apps.get_model("wagtailcore", "Page")
    texts = {page.slug: page for page in apps.get_model("cms", "Page").objects.filter(page_type="legal")}
    taken = set(
        Page.objects.filter(path__startswith=home.path, depth=home.depth + 1)
        .values_list("slug", flat=True)
    )
    for slug in [*POLICIES, *sorted(set(texts) - set(POLICIES))]:
        if slug in taken:
            continue
        old = texts.get(slug)
        title = old.title if old else POLICIES[slug][0]
        add_child(
            apps, "PolicyPage", parent=home, slug=slug, title=title,
            policy_text=text_to_html(old.body) if old and old.body.strip()
            else headings_html(POLICIES[slug][1] if slug in POLICIES else []),
            seo_title=old.seo_title if old else "",
            search_description=old.seo_description if old else "",
            live=bool(old and old.status == "published"),
        )
    if "about" not in taken and not apps.get_model("editorial", "AboutPage").objects.exists():
        add_child(apps, "AboutPage", parent=home, live=True, **about_values())


class Migration(migrations.Migration):
    dependencies = [
        ("editorial", "0004_aboutpage_policypage"),
        ("cms", "0002_aboutsettings"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(add_pages, migrations.RunPython.noop)]
