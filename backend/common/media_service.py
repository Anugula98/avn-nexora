"""
Centralized media service for image uploads, URL generation, transformations and deletion.

This module provides a single source of truth for all Cloudinary operations,
ensuring consistent URL generation, optimization, and secure credential handling.
"""

from __future__ import annotations

import io
import logging
import re
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import cloudinary
import cloudinary.uploader
import cloudinary.utils
from django.conf import settings

from common.cloudinary_storage import get_allowed_cloudinary_domains
from common.upload_checks import UploadRejectedError, check_pdf, check_picture, is_private_folder

logger = logging.getLogger("media_service")


@dataclass(frozen=True)
class ImageUrl:
    """Represents a Cloudinary image URL with metadata."""

    secure_url: str
    public_id: str
    width: int
    height: int
    format: str
    resource_type: str = "image"

    def __str__(self) -> str:
        return self.secure_url


class MediaServiceError(Exception):
    """Base exception for media service errors."""

    pass


class MediaConfigurationError(MediaServiceError):
    """Raised when Cloudinary is not properly configured."""

    pass


class MediaUploadError(MediaServiceError):
    """Raised when file upload to Cloudinary fails."""

    pass


class MediaDeleteError(MediaServiceError):
    """Raised when file deletion from Cloudinary fails."""

    pass


class MediaService:
    """
    Centralized service for Cloudinary media operations.

    Handles:
    - Cloudinary configuration from Django settings
    - Public image URL generation with optimization
    - Private file storage and retrieval
    - Image uploads with validation
    - Transformation and responsive sizing
    - Secure credential management (never exposed to frontend)
    """

    # Cloudinary secure URL domain
    CDN_DOMAIN = "res.cloudinary.com"
    UPLOAD_TIMEOUT_SECONDS = 30

    def __init__(self) -> None:
        """Initialize media service with Django settings."""
        self._ensure_configured()

    @staticmethod
    def _ensure_configured() -> None:
        """Ensure Cloudinary is configured with valid credentials."""
        cloud_name = getattr(settings, "CLOUDINARY_CLOUD_NAME", "").strip()
        api_key = getattr(settings, "CLOUDINARY_API_KEY", "").strip()
        api_secret = getattr(settings, "CLOUDINARY_API_SECRET", "").strip()

        # Also support CLOUDINARY_URL env format
        cloudinary_url = getattr(settings, "CLOUDINARY_URL", "").strip()
        if cloudinary_url:
            try:
                parsed = urlparse(cloudinary_url)
                cloud_name = parsed.hostname or cloud_name
                api_key = parsed.username or api_key
                api_secret = parsed.password or api_secret
            except Exception as exc:
                logger.warning(f"Failed to parse CLOUDINARY_URL: {exc}")

        if not all([cloud_name, api_key, api_secret]):
            raise MediaConfigurationError(
                "Cloudinary not properly configured. "
                "Set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET."
            )

        cloudinary.config(
            cloud_name=cloud_name,
            api_key=api_key,
            api_secret=api_secret,
            secure=True,
        )

    @staticmethod
    def is_configured() -> bool:
        """Check if Cloudinary is properly configured."""
        try:
            MediaService._ensure_configured()
            return True
        except MediaConfigurationError:
            return False

    @staticmethod
    def _get_folder_prefix() -> str:
        """Get Cloudinary folder prefix from settings."""
        prefix = getattr(settings, "CLOUDINARY_FOLDER_PREFIX", "avn-nexora").strip("/")
        return prefix if prefix else "avn-nexora"

    @staticmethod
    def validate_image_url(url: str) -> bool:
        """
        Validate that a URL is a proper Cloudinary secure delivery URL.

        Returns True only for URLs from res.cloudinary.com with proper format.
        """
        if not url or not isinstance(url, str):
            return False

        try:
            parsed = urlparse(url)
        except Exception:
            return False

        # Must be HTTPS
        if parsed.scheme != "https":
            return False

        # Must be from an allowed Cloudinary domain
        if parsed.netloc.lower() not in get_allowed_cloudinary_domains():
            return False

        # Must have proper path structure: /cloudname/image/upload/...
        if not re.match(r"^/[^/]+/image/upload/", parsed.path):
            return False

        return True

    @staticmethod
    def is_valid_cloudinary_url(url: str) -> bool:
        """Alias for validate_image_url for backward compatibility."""
        return MediaService.validate_image_url(url)

    @staticmethod
    def generate_responsive_url(
        public_id: str,
        width: int,
        height: int | None = None,
        crop: str = "limit",
        quality: str = "auto",
        format_: str = "auto",
    ) -> str:
        """
        Generate an optimized Cloudinary URL with responsive sizing.

        Args:
            public_id: Cloudinary public ID (without .extension)
            width: Desired width in pixels
            height: Desired height in pixels (optional)
            crop: Cloudinary crop mode (default: 'limit')
            quality: Image quality (default: 'auto')
            format_: Output format (default: 'auto' for WebP/AVIF)

        Returns:
            HTTPS URL from res.cloudinary.com with optimizations
        """
        MediaService._ensure_configured()

        options = {
            "width": width,
            "crop": crop,
            "quality": quality,
            "fetch_format": format_,
            "secure": True,
        }

        if height:
            options["height"] = height

        url, _ = cloudinary.utils.cloudinary_url(public_id, **options)
        return str(url)

    @staticmethod
    def generate_srcset(
        public_id: str,
        widths: tuple[int, ...] = (300, 600, 1200),
        height: int | None = None,
    ) -> dict[str, str]:
        """
        Generate a srcset-compatible dictionary of responsive image URLs.

        Args:
            public_id: Cloudinary public ID
            widths: Tuple of pixel widths for srcset
            height: Optional fixed height

        Returns:
            Dictionary mapping width descriptors to URLs
        """
        srcset = {}
        for width in widths:
            url = MediaService.generate_responsive_url(public_id, width, height)
            srcset[f"{width}w"] = url
        return srcset

    @staticmethod
    def upload_image(
        file_obj: Any,
        public_id: str | None = None,
        folder: str | None = None,
        resource_type: str = "image",
        overwrite: bool = False,
    ) -> ImageUrl:
        """
        Check a picture (or, with resource_type "raw", a PDF) and publish it on Cloudinary.

        Everything uploaded here gets a public address. Customer files belong in
        ``printing.storage.save_private_object``.

        Args:
            file_obj: File-like object or bytes
            public_id: Custom public ID (default: auto-generated UUID)
            folder: Folder under CLOUDINARY_FOLDER_PREFIX (default: the prefix itself)
            resource_type: Resource type (default: 'image')
            overwrite: Whether to overwrite existing public_id

        Returns:
            ImageUrl with secure URL and metadata

        Raises:
            MediaUploadError: If the file is refused or the upload fails
        """
        MediaService._ensure_configured()

        public_id = public_id or uuid.uuid4().hex
        prefix = MediaService._get_folder_prefix()
        folder = (folder or "").strip("/")
        if is_private_folder(folder):
            raise MediaUploadError("A private folder cannot hold public files.")
        full_public_id = "/".join(part for part in (prefix, folder, public_id) if part)
        try:
            if resource_type == "raw":
                content = check_pdf(file_obj)
            else:
                content, _ = check_picture(file_obj)
        except UploadRejectedError as exc:
            raise MediaUploadError(str(exc)) from exc

        try:
            result = cloudinary.uploader.upload(
                io.BytesIO(content),
                public_id=full_public_id,
                resource_type=resource_type,
                overwrite=overwrite,
                timeout=MediaService.UPLOAD_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            raise MediaUploadError(f"Failed to upload image: {exc}") from exc

        secure_url = result.get("secure_url") or result.get("url")
        if not secure_url:
            raise MediaUploadError("Upload succeeded but no secure URL returned")

        return ImageUrl(
            secure_url=str(secure_url),
            public_id=str(result.get("public_id", full_public_id)),
            width=int(result.get("width", 0)),
            height=int(result.get("height", 0)),
            format=str(result.get("format", "unknown")),
            resource_type=str(result.get("resource_type", "image")),
        )

    @staticmethod
    def delete_image(public_id: str, resource_type: str = "image") -> bool:
        """
        Delete an image from Cloudinary.

        Args:
            public_id: Cloudinary public ID
            resource_type: Resource type (default: 'image')

        Returns:
            True if deletion succeeded

        Raises:
            MediaDeleteError: If deletion fails
        """
        MediaService._ensure_configured()

        try:
            result = cloudinary.uploader.destroy(
                public_id,
                resource_type=resource_type,
                invalidate=True,  # Invalidate CDN cache
            )
            return result.get("result") == "ok"
        except Exception as exc:
            raise MediaDeleteError(f"Failed to delete {public_id}: {exc}") from exc

    @staticmethod
    def get_public_id_from_url(url: str) -> str | None:
        """
        Extract public ID from a Cloudinary URL.

        Args:
            url: Cloudinary secure URL

        Returns:
            Public ID or None if not a valid Cloudinary URL
        """
        if not MediaService.validate_image_url(url):
            return None

        try:
            parsed = urlparse(url)
            # Path format: /cloudname/image/upload/[options]/public_id.ext
            # Extract everything after upload/ and remove extension
            path = parsed.path
            match = re.search(r"/image/upload/(.+?)(\.[^./]+)?$", path)
            if match:
                # Might contain transformations like f_auto,q_auto before the filename
                # Remove transformations to get to public ID
                parts = match.group(1).split("/")[-1]  # Get last part after /
                return parts.split(".")[0] if "." in parts else parts
        except Exception as exc:
            logger.warning(f"Failed to extract public ID from {url}: {exc}")

        return None

    @staticmethod
    def repair_image_url(url: str) -> str | None:
        """
        Attempt to repair or normalize an image URL.

        Handles:
        - Incorrect domain names
        - Missing secure https
        - Missing optimizations

        Args:
            url: Potentially incorrect image URL

        Returns:
            Corrected URL or None if unrepairable
        """
        if not url or not isinstance(url, str):
            return None

        # Already correct
        if MediaService.validate_image_url(url):
            return url

        # Try to extract public ID and regenerate URL
        try:
            parsed = urlparse(url)

            # Handle asset.cloudinary.com and similar errors
            if "cloudinary.com" in parsed.netloc:
                # Try to find path that looks like a public ID
                path_parts = parsed.path.strip("/").split("/")
                if len(path_parts) >= 3:
                    # Might be in format: .../path/to/public_id or similar
                    # Try to reconstruct
                    return None

            # If we can extract any public ID pattern, try uploading it again
            # For now, return None as it needs manual intervention
            return None
        except Exception as exc:
            logger.warning(f"Failed to repair URL {url}: {exc}")
            return None


# Global singleton instance
_media_service_instance: MediaService | None = None


def get_media_service() -> MediaService:
    """Get or create the global media service instance."""
    global _media_service_instance
    if _media_service_instance is None:
        _media_service_instance = MediaService()
    return _media_service_instance
