from django.core.management.base import BaseCommand

from labels.starters import ensure_starter_templates


class Command(BaseCommand):
    help = "Create the starter label templates that do not exist yet (safe to run again)."

    def handle(self, *args: object, **options: object) -> None:
        created = ensure_starter_templates()
        self.stdout.write(f"Created {len(created)} template(s): {', '.join(created) or 'none'}")
