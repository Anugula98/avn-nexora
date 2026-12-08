"""
Management command to repair invalid Cloudinary image URLs in database records.

This command scans all ProductMedia records and repairs invalid image URLs:
- Converts asset.cloudinary.com to res.cloudinary.com
- Validates Cloudinary URL format
- Supports dry-run mode to preview changes
- Logs all repairs for audit trail

Usage:
    python manage.py repair_cloudinary_urls --dry-run
    python manage.py repair_cloudinary_urls
    python manage.py repair_cloudinary_urls --verbose
"""

from urllib.parse import urlparse, urlunparse

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from catalog.models import ProductMedia
from common.media_service import MediaConfigurationError, MediaService


class Command(BaseCommand):
    help = "Repair invalid Cloudinary URLs in database records"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview changes without modifying database",
        )
        parser.add_argument(
            "--verbose",
            action="store_true",
            help="Show detailed output for each record",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=100,
            help="Number of records to process per batch (default: 100)",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        verbose = options["verbose"]
        batch_size = options["batch_size"]

        self.stdout.write(
            self.style.SUCCESS("🔧 Starting Cloudinary URL repair...")
        )

        if dry_run:
            self.stdout.write(
                self.style.WARNING("⚠️  DRY RUN MODE: No changes will be made")
            )

        # Validate Cloudinary configuration
        try:
            media_service = MediaService()
        except MediaConfigurationError as e:
            raise CommandError(
                f"❌ Cloudinary not configured: {str(e)}"
            ) from e

        # Find records with invalid URLs
        invalid_records = self._find_invalid_records()

        if not invalid_records:
            self.stdout.write(self.style.SUCCESS("✅ No invalid URLs found"))
            return

        self.stdout.write(
            self.style.WARNING(f"Found {len(invalid_records)} records with invalid URLs")
        )

        # Process records in batches
        repaired_count = 0
        error_count = 0

        with transaction.atomic():
            for i, record in enumerate(invalid_records, 1):
                try:
                    if self._repair_record(record, media_service, verbose):
                        repaired_count += 1
                        if not dry_run:
                            record.save()
                except Exception as e:
                    error_count += 1
                    self.stdout.write(
                        self.style.ERROR(f"  ❌ Error processing record {record.id}: {str(e)}")
                    )

                # Batch progress update
                if i % batch_size == 0:
                    self.stdout.write(
                        f"Progress: {i}/{len(invalid_records)} records processed..."
                    )

            if not dry_run:
                self.stdout.write(
                    self.style.SUCCESS(f"✅ Fixed {repaired_count} records")
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f"[DRY RUN] Would fix {repaired_count} records")
                )

        if error_count > 0:
            self.stdout.write(
                self.style.ERROR(f"❌ {error_count} records failed to repair")
            )

    def _find_invalid_records(self) -> list:
        """Find all ProductMedia records with invalid Cloudinary URLs."""
        # Look for records with:
        # 1. asset.cloudinary.com (should be res.cloudinary.com)
        # 2. assets.cloudinary.com (should be res.cloudinary.com)
        # 3. Missing https protocol
        # 4. Invalid path structure

        invalid_records = ProductMedia.objects.filter(
            Q(image_url__contains="asset.cloudinary.com") |
            Q(image_url__contains="assets.cloudinary.com") |
            Q(image_url__startswith="http://res.cloudinary.com") |
            (
                Q(image_url__contains="res.cloudinary.com") &
                ~Q(image_url__contains="/image/upload/")
            )
        ).exclude(image_url__exact="")

        return list(invalid_records)

    def _repair_record(
        self,
        record: ProductMedia,
        media_service: MediaService,
        verbose: bool = False,
    ) -> bool:
        """
        Repair a single ProductMedia record.

        Returns True if repairs were made, False if URL is already valid.
        """
        original_url = record.image_url
        repaired_url = self._repair_url(original_url)

        if repaired_url == original_url:
            if verbose:
                self.stdout.write(f"  ✓ ID {record.id}: URL already valid")
            return False

        # Validate repaired URL
        if not media_service.is_valid_cloudinary_url(repaired_url):
            self.stdout.write(
                self.style.WARNING(
                    f"  ⚠️  ID {record.id}: Repaired URL still invalid: {repaired_url}"
                )
            )
            return False

        record.image_url = repaired_url

        # Repair thumbnail and medium URLs if they exist
        if record.thumb_url:
            record.thumb_url = self._repair_url(record.thumb_url)

        if record.medium_url:
            record.medium_url = self._repair_url(record.medium_url)

        if verbose:
            self.stdout.write(
                self.style.SUCCESS(f"  ✓ ID {record.id}: URL repaired")
            )
            self.stdout.write(f"    From: {original_url}")
            self.stdout.write(f"    To:   {repaired_url}")

        return True

    def _repair_url(self, url: str) -> str:
        """Repair a single URL by fixing common Cloudinary issues."""
        if not url:
            return url

        try:
            parsed = urlparse(url)
        except Exception:
            return url

        # Fix domain: asset.cloudinary.com or assets.cloudinary.com -> res.cloudinary.com
        if parsed.hostname in ("asset.cloudinary.com", "assets.cloudinary.com"):
            parsed = parsed._replace(netloc="res.cloudinary.com")

        # Fix protocol: must be https
        if parsed.scheme == "http":
            parsed = parsed._replace(scheme="https")

        # Reconstruct URL
        repaired_url = urlunparse(parsed)

        return repaired_url
