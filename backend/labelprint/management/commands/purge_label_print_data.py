from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from labelprint.services import PrintQueueError, purge_old_print_data


class Command(BaseCommand):
    help = (
        "Delete print-agent nonces older than one hour and clear the ZPL script of print orders "
        "that finished more than --days days ago (default LABEL_SCRIPT_RETENTION_DAYS). Hash, "
        "state and audit are kept. Celery beat runs this daily (purge-label-print-data)."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--days", type=int, default=None, help="Keep scripts this many days")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            result = purge_old_print_data(script_days=options["days"])
        except PrintQueueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(
            f"Deleted {result['nonces_deleted']} agent nonces; "
            f"cleared {result['scripts_cleared']} print scripts."
        )
