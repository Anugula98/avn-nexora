"""
Tests for MediaService - Cloudinary media operations.

Tests cover:
- URL validation and repair
- Responsive URL generation
- Srcset generation
- Image upload/delete
- Configuration validation
- Error handling
"""

from unittest.mock import patch

import pytest
from django.test import TestCase, override_settings

from common.media_service import (
    ImageUrl,
    MediaConfigurationError,
    MediaDeleteError,
    MediaService,
    MediaUploadError,
)
from common.testing import png_file


class MediaServiceConfigurationTests(TestCase):
    """Test MediaService configuration handling."""

    def test_configuration_from_env_vars(self):
        """Test that MediaService can be initialized with env vars."""
        with override_settings(
            CLOUDINARY_CLOUD_NAME="test-cloud",
            CLOUDINARY_API_KEY="test-key",
            CLOUDINARY_API_SECRET="test-secret",
        ):
            service = MediaService()
            assert service is not None

    def test_configuration_missing_raises_error(self):
        """Test that missing configuration raises MediaConfigurationError."""
        with override_settings(
            CLOUDINARY_CLOUD_NAME="",
            CLOUDINARY_API_KEY="",
            CLOUDINARY_API_SECRET="",
            CLOUDINARY_URL="",
        ):
            with pytest.raises(MediaConfigurationError):
                MediaService()

    def test_is_configured_returns_true_when_valid(self):
        """Test that is_configured returns True when properly configured."""
        with override_settings(
            CLOUDINARY_CLOUD_NAME="test-cloud",
            CLOUDINARY_API_KEY="test-key",
            CLOUDINARY_API_SECRET="test-secret",
        ):
            assert MediaService.is_configured() is True

    def test_is_configured_returns_false_when_invalid(self):
        """Test that is_configured returns False when not configured."""
        with override_settings(
            CLOUDINARY_CLOUD_NAME="",
            CLOUDINARY_API_KEY="",
            CLOUDINARY_API_SECRET="",
        ):
            assert MediaService.is_configured() is False


class MediaServiceUrlValidationTests(TestCase):
    """Test URL validation and repair."""

    valid_url = "https://res.cloudinary.com/demo/image/upload/v1234567890/sample.jpg"
    invalid_domain = "https://asset.cloudinary.com/demo/image/upload/sample.jpg"
    invalid_protocol = "http://res.cloudinary.com/demo/image/upload/sample.jpg"
    invalid_path = "https://res.cloudinary.com/demo/raw/upload/sample.txt"

    def test_validate_valid_url(self):
        """Test that valid Cloudinary URLs are validated correctly."""
        assert MediaService.validate_image_url(self.valid_url) is True

    @override_settings(CLOUDINARY_ALLOWED_DOMAINS=["res.cloudinary.com"])
    def test_validate_invalid_domain(self):
        """Test that invalid domain fails validation."""
        assert MediaService.validate_image_url(self.invalid_domain) is False

    def test_validate_custom_allowed_domains_setting(self):
        """Test that CLOUDINARY_ALLOWED_DOMAINS supports comma-separated domains and URLs."""
        with override_settings(
            CLOUDINARY_ALLOWED_DOMAINS="res.cloudinary.com, https://asset.cloudinary.com/"
        ):
            assert MediaService.validate_image_url(self.valid_url) is True
            assert MediaService.validate_image_url(self.invalid_domain) is True

    def test_validate_invalid_protocol(self):
        """Test that non-https protocol fails validation."""
        assert MediaService.validate_image_url(self.invalid_protocol) is False

    def test_validate_invalid_path(self):
        """Test that non-image paths fail validation."""
        assert MediaService.validate_image_url(self.invalid_path) is False

    def test_validate_empty_url(self):
        """Test that empty URL is invalid."""
        assert MediaService.validate_image_url("") is False

    def test_validate_none_url(self):
        """Test that None URL is invalid."""
        assert MediaService.validate_image_url(None) is False

    def test_is_valid_cloudinary_url_alias(self):
        """Test that is_valid_cloudinary_url is an alias for validate_image_url."""
        assert (
            MediaService.is_valid_cloudinary_url(self.valid_url)
            == MediaService.validate_image_url(self.valid_url)
        )

    def test_validate_url_with_transformations(self):
        """Test validation of URL with transformations."""
        url_with_transforms = (
            "https://res.cloudinary.com/demo/image/upload/"
            "f_auto,q_auto,w_800/v1234567890/sample.jpg"
        )
        assert MediaService.validate_image_url(url_with_transforms) is True

    def test_validate_url_malformed(self):
        """Test that malformed URLs fail gracefully."""
        assert MediaService.validate_image_url("not a url") is False
        assert MediaService.validate_image_url("http://") is False


class MediaServiceResponsiveUrlTests(TestCase):
    """Test responsive URL generation."""

    @override_settings(
        CLOUDINARY_CLOUD_NAME="test-cloud",
        CLOUDINARY_API_KEY="test-key",
        CLOUDINARY_API_SECRET="test-secret",
    )
    @patch("cloudinary.utils.cloudinary_url")
    def test_generate_responsive_url_basic(self, mock_cloudinary_url):
        """Test basic responsive URL generation."""
        mock_cloudinary_url.return_value = (
            "https://res.cloudinary.com/test-cloud/image/upload/w_300/sample.jpg",
            {}
        )

        url = MediaService.generate_responsive_url("sample", width=300)

        assert url == "https://res.cloudinary.com/test-cloud/image/upload/w_300/sample.jpg"
        mock_cloudinary_url.assert_called_once()

    @override_settings(
        CLOUDINARY_CLOUD_NAME="test-cloud",
        CLOUDINARY_API_KEY="test-key",
        CLOUDINARY_API_SECRET="test-secret",
    )
    @patch("cloudinary.utils.cloudinary_url")
    def test_generate_responsive_url_with_height(self, mock_cloudinary_url):
        """Test responsive URL generation with height."""
        mock_cloudinary_url.return_value = (
            "https://res.cloudinary.com/test-cloud/image/upload/w_300,h_200/sample.jpg",
            {}
        )

        MediaService.generate_responsive_url("sample", width=300, height=200)

        call_kwargs = mock_cloudinary_url.call_args[1]
        assert call_kwargs["width"] == 300
        assert call_kwargs["height"] == 200

    @override_settings(
        CLOUDINARY_CLOUD_NAME="test-cloud",
        CLOUDINARY_API_KEY="test-key",
        CLOUDINARY_API_SECRET="test-secret",
    )
    @patch("cloudinary.utils.cloudinary_url")
    def test_generate_responsive_url_includes_optimizations(self, mock_cloudinary_url):
        """Test that generated URLs include quality and format optimizations."""
        mock_cloudinary_url.return_value = (
            "https://res.cloudinary.com/test-cloud/image/upload/"
            "f_auto,q_auto,w_300/sample.jpg",
            {}
        )

        MediaService.generate_responsive_url("sample", width=300)

        call_kwargs = mock_cloudinary_url.call_args[1]
        assert call_kwargs["quality"] == "auto"
        assert call_kwargs["fetch_format"] == "auto"


class MediaServiceSrcsetTests(TestCase):
    """Test srcset generation."""

    @override_settings(
        CLOUDINARY_CLOUD_NAME="test-cloud",
        CLOUDINARY_API_KEY="test-key",
        CLOUDINARY_API_SECRET="test-secret",
    )
    @patch("cloudinary.utils.cloudinary_url")
    def test_generate_srcset_default_widths(self, mock_cloudinary_url):
        """Test srcset generation with default widths."""
        def mock_url(public_id, **kwargs):
            width = kwargs.get("width", 300)
            return (
                f"https://res.cloudinary.com/test-cloud/image/upload/"
                f"f_auto,q_auto,w_{width}/sample.jpg",
                {}
            )

        mock_cloudinary_url.side_effect = mock_url

        srcset = MediaService.generate_srcset("sample")

        assert "300w" in srcset
        assert "600w" in srcset
        assert "1200w" in srcset
        assert len(srcset) == 3

    @override_settings(
        CLOUDINARY_CLOUD_NAME="test-cloud",
        CLOUDINARY_API_KEY="test-key",
        CLOUDINARY_API_SECRET="test-secret",
    )
    @patch("cloudinary.utils.cloudinary_url")
    def test_generate_srcset_custom_widths(self, mock_cloudinary_url):
        """Test srcset generation with custom widths."""
        def mock_url(public_id, **kwargs):
            width = kwargs.get("width", 400)
            return (
                f"https://res.cloudinary.com/test-cloud/image/upload/w_{width}/sample.jpg",
                {}
            )

        mock_cloudinary_url.side_effect = mock_url

        srcset = MediaService.generate_srcset("sample", widths=(400, 800))

        assert "400w" in srcset
        assert "800w" in srcset
        assert len(srcset) == 2


class MediaServiceUploadTests(TestCase):
    """Test image upload operations."""

    @override_settings(
        CLOUDINARY_CLOUD_NAME="test-cloud",
        CLOUDINARY_API_KEY="test-key",
        CLOUDINARY_API_SECRET="test-secret",
    )
    @patch("cloudinary.uploader.upload")
    def test_upload_image_success(self, mock_upload):
        """Test successful image upload."""
        mock_upload.return_value = {
            "secure_url": "https://res.cloudinary.com/test-cloud/image/upload/sample.jpg",
            "public_id": "avn-nexora/sample",
            "width": 800,
            "height": 600,
            "format": "jpg",
            "resource_type": "image",
        }

        file_obj = png_file()
        result = MediaService.upload_image(file_obj)

        assert isinstance(result, ImageUrl)
        assert result.secure_url == "https://res.cloudinary.com/test-cloud/image/upload/sample.jpg"
        assert result.width == 800
        assert result.height == 600

    @override_settings(
        CLOUDINARY_CLOUD_NAME="test-cloud",
        CLOUDINARY_API_KEY="test-key",
        CLOUDINARY_API_SECRET="test-secret",
    )
    @patch("cloudinary.uploader.upload")
    def test_upload_image_failure(self, mock_upload):
        """Test upload failure handling."""
        mock_upload.side_effect = Exception("Upload failed")

        file_obj = png_file()

        with pytest.raises(MediaUploadError):
            MediaService.upload_image(file_obj)

    @override_settings(
        CLOUDINARY_CLOUD_NAME="test-cloud",
        CLOUDINARY_API_KEY="test-key",
        CLOUDINARY_API_SECRET="test-secret",
    )
    @patch("cloudinary.uploader.upload")
    def test_upload_image_no_secure_url(self, mock_upload):
        """Test handling when upload returns no secure URL."""
        mock_upload.return_value = {
            "public_id": "avn-nexora/sample",
            "width": 800,
            "height": 600,
        }

        file_obj = png_file()

        with pytest.raises(MediaUploadError):
            MediaService.upload_image(file_obj)


class MediaServiceDeleteTests(TestCase):
    """Test image deletion operations."""

    @override_settings(
        CLOUDINARY_CLOUD_NAME="test-cloud",
        CLOUDINARY_API_KEY="test-key",
        CLOUDINARY_API_SECRET="test-secret",
    )
    @patch("cloudinary.uploader.destroy")
    def test_delete_image_success(self, mock_destroy):
        """Test successful image deletion."""
        mock_destroy.return_value = {"result": "ok"}

        result = MediaService.delete_image("test-public-id")

        assert result is True
        mock_destroy.assert_called_once_with(
            "test-public-id",
            resource_type="image",
            invalidate=True,
        )

    @override_settings(
        CLOUDINARY_CLOUD_NAME="test-cloud",
        CLOUDINARY_API_KEY="test-key",
        CLOUDINARY_API_SECRET="test-secret",
    )
    @patch("cloudinary.uploader.destroy")
    def test_delete_image_failure(self, mock_destroy):
        """Test deletion failure handling."""
        mock_destroy.side_effect = Exception("Delete failed")

        with pytest.raises(MediaDeleteError):
            MediaService.delete_image("test-public-id")


class MediaServicePublicIdExtractionTests(TestCase):
    """Test public ID extraction from URLs."""

    valid_url = "https://res.cloudinary.com/demo/image/upload/v1234567890/sample.jpg"
    invalid_url = "https://asset.cloudinary.com/demo/image/upload/sample.jpg"

    def test_extract_public_id_from_valid_url(self):
        """Test extracting public ID from valid Cloudinary URL."""
        public_id = MediaService.get_public_id_from_url(self.valid_url)
        assert public_id == "sample" or public_id == "v1234567890/sample"

    @override_settings(CLOUDINARY_ALLOWED_DOMAINS=["res.cloudinary.com"])
    def test_extract_public_id_from_invalid_url(self):
        """Test that None is returned for invalid URLs."""
        public_id = MediaService.get_public_id_from_url(self.invalid_url)
        assert public_id is None

    def test_extract_public_id_from_url_with_transforms(self):
        """Test public ID extraction from URL with transformations."""
        url = (
            "https://res.cloudinary.com/demo/image/upload/"
            "f_auto,q_auto,w_800/v1234567890/sample.jpg"
        )
        public_id = MediaService.get_public_id_from_url(url)
        assert public_id is not None
