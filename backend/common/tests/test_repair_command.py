"""
Tests for repair_cloudinary_urls management command.

Tests cover:
- URL detection and validation
- Dry-run mode
- Batch processing
- Error handling
- Logging and feedback
"""

import uuid
from io import StringIO

import pytest
from django.core.management import call_command
from django.test import TestCase, override_settings

from catalog.models import Brand, Category, Product, ProductVariant
from media_master.models import MediaAsset


@override_settings(
    CLOUDINARY_CLOUD_NAME="test-cloud",
    CLOUDINARY_API_KEY="test-key",
    CLOUDINARY_API_SECRET="test-secret",
)
class RepairCloudinaryUrlsCommandTests(TestCase):
    """Test the repair_cloudinary_urls management command."""

    def setUp(self):
        """Set up test data."""
        self.product = Product.objects.create(
            name="Test Product",
            slug="test-product",
            product_type=Product.TYPE_ACCESSORY,
            brand=Brand.objects.create(name="TestBrand", slug="test-brand"),
            category=Category.objects.create(name="TestCat", slug="test-cat"),
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku="TEST-001",
            title="Test Variant",
            price_inr=100,
        )

    def test_no_invalid_urls(self):
        """Test that command handles case with no invalid URLs."""
        # Create media with valid URL
        MediaAsset.objects.create(
            asset_code=uuid.uuid4().hex,
            name="DEMO picture",
            secure_url="https://res.cloudinary.com/demo/image/upload/v123/sample.jpg",
        )

        out = StringIO()
        call_command("repair_cloudinary_urls", stdout=out)

        output = out.getvalue()
        assert "No invalid URLs found" in output or "âœ…" in output

    def test_detect_asset_cloudinary_domain(self):
        """Test detection of asset.cloudinary.com URLs."""
        # Create media with invalid domain
        MediaAsset.objects.create(
            asset_code=uuid.uuid4().hex,
            name="DEMO picture",
            secure_url="https://asset.cloudinary.com/demo/image/upload/sample.jpg",
        )

        out = StringIO()
        call_command("repair_cloudinary_urls", dry_run=True, stdout=out)

        output = out.getvalue()
        assert "Found" in output or "DRY RUN" in output

    def test_detect_assets_cloudinary_domain(self):
        """Test detection of assets.cloudinary.com URLs."""
        # Create media with invalid domain
        MediaAsset.objects.create(
            asset_code=uuid.uuid4().hex,
            name="DEMO picture",
            secure_url="https://assets.cloudinary.com/demo/image/upload/sample.jpg",
        )

        out = StringIO()
        call_command("repair_cloudinary_urls", dry_run=True, stdout=out)

        output = out.getvalue()
        assert "Found" in output or "DRY RUN" in output

    def test_detect_http_protocol(self):
        """Test detection of HTTP (non-HTTPS) URLs."""
        # Create media with http protocol
        MediaAsset.objects.create(
            asset_code=uuid.uuid4().hex,
            name="DEMO picture",
            secure_url="http://res.cloudinary.com/demo/image/upload/sample.jpg",
        )

        out = StringIO()
        call_command("repair_cloudinary_urls", dry_run=True, stdout=out)

        output = out.getvalue()
        assert "Found" in output or "DRY RUN" in output

    def test_dry_run_does_not_modify_database(self):
        """Test that dry-run mode doesn't modify the database."""
        original_url = "https://asset.cloudinary.com/demo/image/upload/sample.jpg"
        media = MediaAsset.objects.create(
            asset_code=uuid.uuid4().hex,
            name="DEMO picture",
            secure_url=original_url,
        )

        out = StringIO()
        call_command("repair_cloudinary_urls", dry_run=True, stdout=out)

        # Refresh from database and verify URL unchanged
        media.refresh_from_db()
        assert media.secure_url == original_url

    def test_repair_domain(self):
        """Test that asset.cloudinary.com is repaired to res.cloudinary.com."""
        invalid_url = "https://asset.cloudinary.com/demo/image/upload/sample.jpg"
        media = MediaAsset.objects.create(
            asset_code=uuid.uuid4().hex,
            name="DEMO picture",
            secure_url=invalid_url,
        )

        out = StringIO()
        call_command("repair_cloudinary_urls", stdout=out)

        # Refresh from database and verify URL is fixed
        media.refresh_from_db()
        assert "res.cloudinary.com" in media.secure_url
        assert "asset.cloudinary.com" not in media.secure_url

    def test_repair_protocol(self):
        """Test that http is repaired to https."""
        invalid_url = "http://res.cloudinary.com/demo/image/upload/sample.jpg"
        media = MediaAsset.objects.create(
            asset_code=uuid.uuid4().hex,
            name="DEMO picture",
            secure_url=invalid_url,
        )

        out = StringIO()
        call_command("repair_cloudinary_urls", stdout=out)

        # Refresh from database and verify protocol is fixed
        media.refresh_from_db()
        assert media.secure_url.startswith("https://")

    def test_repair_thumbnail_urls(self):
        """Test that thumbnail URLs are also repaired."""
        media = MediaAsset.objects.create(
            asset_code=uuid.uuid4().hex,
            name="DEMO picture",
            secure_url="https://asset.cloudinary.com/demo/image/upload/sample.jpg",
            thumb_url="https://asset.cloudinary.com/demo/image/upload/w_300/sample.jpg",
            medium_url="https://asset.cloudinary.com/demo/image/upload/w_800/sample.jpg",
        )

        out = StringIO()
        call_command("repair_cloudinary_urls", stdout=out)

        # Refresh and verify all URLs are fixed
        media.refresh_from_db()
        assert "res.cloudinary.com" in media.secure_url
        assert "res.cloudinary.com" in media.thumb_url
        assert "res.cloudinary.com" in media.medium_url

    def test_verbose_output(self):
        """Test verbose output shows details of repairs."""
        MediaAsset.objects.create(
            asset_code=uuid.uuid4().hex,
            name="DEMO picture",
            secure_url="https://asset.cloudinary.com/demo/image/upload/sample.jpg",
        )

        out = StringIO()
        call_command("repair_cloudinary_urls", verbose=True, stdout=out)

        output = out.getvalue()
        # Should show repair details in verbose mode
        assert any(word in output for word in ["From:", "To:", "repaired", "âœ“"])

    def test_batch_processing(self):
        """Test that command processes records in batches."""
        # Create multiple media records
        for i in range(5):
            MediaAsset.objects.create(
                asset_code=uuid.uuid4().hex,
                name="DEMO picture",
                secure_url=f"https://asset.cloudinary.com/demo/image/upload/sample{i}.jpg",
            )

        out = StringIO()
        call_command("repair_cloudinary_urls", batch_size=2, stdout=out)

        output = out.getvalue()
        # Should show progress updates
        assert "Progress" in output or "Fixed" in output or "âœ…" in output

    def test_unconfigured_cloudinary_raises_error(self):
        """Test that command errors gracefully when Cloudinary is not configured."""
        with override_settings(
            CLOUDINARY_CLOUD_NAME="",
            CLOUDINARY_API_KEY="",
            CLOUDINARY_API_SECRET="",
        ):
            out = StringIO()
            from django.core.management.base import CommandError

            with pytest.raises(CommandError):
                call_command("repair_cloudinary_urls", stdout=out)

    def test_idempotent_repair(self):
        """Test that running repair multiple times is safe (idempotent)."""
        invalid_url = "https://asset.cloudinary.com/demo/image/upload/sample.jpg"
        media = MediaAsset.objects.create(
            asset_code=uuid.uuid4().hex,
            name="DEMO picture",
            secure_url=invalid_url,
        )

        # Run repair first time
        out1 = StringIO()
        call_command("repair_cloudinary_urls", stdout=out1)

        media.refresh_from_db()
        url_after_first = media.secure_url

        # Run repair second time
        out2 = StringIO()
        call_command("repair_cloudinary_urls", stdout=out2)

        media.refresh_from_db()
        url_after_second = media.secure_url

        # URLs should be identical (idempotent)
        assert url_after_first == url_after_second
