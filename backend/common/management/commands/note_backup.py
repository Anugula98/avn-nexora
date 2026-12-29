from __future__ import annotations

import time
from typing import Any

from django.core.cache import cache
from django.core.management.base import BaseCommand

from common.tasks import BACKUP_DONE


class Command(BaseCommand):
    help = "Notes that a backup succeeded (scripts/vps/backup.sh); without it an alert is sent."

    def handle(self, *args: Any, **options: Any) -> None:
        cache.set(BACKUP_DONE, time.time(), timeout=None)
        self.stdout.write("backup noted")
