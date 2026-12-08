from __future__ import annotations

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.compatibility_csv import (
    VALID_COMPAT_CSV_TYPES,
    export_compatibility_csv_text,
    import_compatibility_csv_text,
)


class Command(BaseCommand):
    help = "Import or export product/variant compatibility relationships and rules via CSV."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--type",
            required=True,
            choices=sorted(VALID_COMPAT_CSV_TYPES),
            help="Compatibility dataset type to import or export.",
        )
        parser.add_argument(
            "--file",
            default="",
            help="Path to CSV file (required for import; optional for --export).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate all rows inside a rolled-back transaction without persisting.",
        )
        parser.add_argument(
            "--export",
            action="store_true",
            help="Export existing compatibility records to CSV.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        dataset_type: str = options["type"]
        file_path: str = options["file"]
        dry_run: bool = options["dry_run"]
        do_export: bool = options["export"]

        if do_export:
            csv_text = export_compatibility_csv_text(dataset_type)
            if file_path:
                Path(file_path).write_text(csv_text, encoding="utf-8")
                self.stdout.write(self.style.SUCCESS(f"Exported {dataset_type} to {file_path}"))
            else:
                self.stdout.write(csv_text)
            return

        if not file_path:
            raise CommandError("--file is required when importing.")
        path = Path(file_path)
        if not path.exists():
            raise CommandError(f"File not found: {file_path}")

        content = path.read_text(encoding="utf-8-sig")
        with transaction.atomic():
            processed, errors = import_compatibility_csv_text(dataset_type, content)
            if dry_run:
                transaction.set_rollback(True)

        for err in errors:
            self.stderr.write(self.style.WARNING(err))

        mode_label = "DRY-RUN validated" if dry_run else "Imported"
        self.stdout.write(
            self.style.SUCCESS(
                f"{mode_label} {processed} {dataset_type} row(s) with {len(errors)} error(s)."
            )
        )
        if errors and dry_run:
            raise CommandError("Dry-run completed with validation errors.")
