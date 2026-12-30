"""Put the 2027 policy texts into Wagtail as drafts. Customers see them after "Publish"."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from editorial.models import EditorialHomePage, PolicyPage
from editorial.policy_texts import POLICY_TEXTS


class Command(BaseCommand):
    help = (
        "Saves the 2027 policy texts as drafts in Wagtail. The pages that are live stay as they "
        "are until somebody opens each draft and publishes it."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--only-missing",
            action="store_true",
            help="Leave a page alone when these texts were prepared for it before",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        home = EditorialHomePage.objects.first()
        if home is None:
            raise CommandError("There is no storefront page yet: run seed_storefront first.")
        for slug, (title, text) in POLICY_TEXTS.items():
            page = PolicyPage.objects.filter(slug=slug).order_by("-live", "path").first()
            if page is None:
                page = PolicyPage(title=title, slug=slug, policy_text=text.strip(), live=False)
                home.add_child(instance=page)
            if options["only_missing"] and any(
                saved.content.get("policy_text") == text.strip() for saved in page.revisions.all()
            ):
                continue  # prepared before: what staff changed since then stays
            draft = page.get_latest_revision_as_object()
            draft.title, draft.policy_text = title, text.strip()
            draft.save_revision()
            self.stdout.write(f"Draft saved: {title} (/legal/{slug})")
        self.stdout.write(self.style.SUCCESS("Read each draft in Wagtail, then publish it."))
