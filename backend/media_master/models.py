from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from common import db_constraints as dbc

MEDIA_ROLE_CHOICES = [
    ("primary", "Primary"),
    ("gallery", "Gallery"),
    ("thumbnail", "Thumbnail"),
    ("front_view", "Front View"),
    ("rear_view", "Rear View"),
    ("side_view", "Side View"),
    ("detail_view", "Detail View"),
    ("colour_swatch", "Colour Swatch"),
    ("lifestyle", "Lifestyle"),
    ("feature_image", "Feature Image"),
    ("banner", "Banner"),
    ("mobile_banner", "Mobile Banner"),
    ("logo", "Logo"),
    ("icon", "Icon"),
    ("video", "Video"),
    ("video_thumbnail", "Video Thumbnail"),
    ("instruction_manual", "Instruction Manual"),
    ("technical_datasheet", "Technical Datasheet"),
    ("certificate", "Certificate"),
    ("preview_360", "360 Preview"),
]

ALLOWED_CROP_MODES = {"", "fill", "fit", "limit", "pad", "lfill", "scale", "thumb", "crop"}
ALLOWED_GRAVITIES = {"", "auto", "center", "face", "faces", "north", "south", "east", "west"}
ALLOWED_QUALITIES = {"", "auto", "auto:best", "auto:good", "auto:eco", "auto:low", "80", "90"}
ALLOWED_FORMATS = {"", "auto", "webp", "avif", "jpg", "png", "mp4"}
ALLOWED_TRANSFORM_PARAM_KEYS = {
    "dpr",
    "fetch_format",
    "quality",
    "crop",
    "gravity",
    "width",
    "height",
    "background",
    "radius",
}


class MediaFolder(models.Model):
    code = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=150)
    parent_folder = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children",
    )
    folder_path = models.CharField(max_length=320, unique=True)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "media_folders"
        ordering = ["folder_path"]

    def __str__(self) -> str:
        return self.folder_path


class MediaAsset(models.Model):
    PROVIDER_CLOUDINARY = "cloudinary"
    PROVIDER_LOCAL_PRIVATE = "local_private"
    PROVIDER_EXTERNAL = "external"
    PROVIDER_CHOICES = [
        (PROVIDER_CLOUDINARY, "Cloudinary"),
        (PROVIDER_LOCAL_PRIVATE, "Local Private Storage"),
        (PROVIDER_EXTERNAL, "External"),
    ]

    RESOURCE_IMAGE = "image"
    RESOURCE_VIDEO = "video"
    RESOURCE_RAW = "raw"
    RESOURCE_CHOICES = [
        (RESOURCE_IMAGE, "Image"),
        (RESOURCE_VIDEO, "Video"),
        (RESOURCE_RAW, "Raw Document / 3D File"),
    ]

    DELIVERY_UPLOAD = "upload"
    DELIVERY_AUTHENTICATED = "authenticated"
    DELIVERY_PRIVATE = "private"
    DELIVERY_CHOICES = [
        (DELIVERY_UPLOAD, "Public Upload"),
        (DELIVERY_AUTHENTICATED, "Authenticated"),
        (DELIVERY_PRIVATE, "Private"),
    ]

    UPLOAD_PENDING = "pending"
    UPLOAD_UPLOADED = "uploaded"
    UPLOAD_FAILED = "failed"
    UPLOAD_DELETED = "deleted"
    UPLOAD_STATUS_CHOICES = [
        (UPLOAD_PENDING, "Pending"),
        (UPLOAD_UPLOADED, "Uploaded"),
        (UPLOAD_FAILED, "Failed"),
        (UPLOAD_DELETED, "Deleted"),
    ]

    VERIFICATION_PENDING = "pending"
    VERIFICATION_APPROVED = "approved"
    VERIFICATION_REJECTED = "rejected"
    VERIFICATION_CHOICES = [
        (VERIFICATION_PENDING, "Pending"),
        (VERIFICATION_APPROVED, "Approved"),
        (VERIFICATION_REJECTED, "Rejected"),
    ]

    RIGHTS_PENDING = "pending"
    RIGHTS_APPROVED = "approved"
    RIGHTS_RESTRICTED = "restricted"
    RIGHTS_EXPIRED = "expired"
    RIGHTS_CHOICES = [
        (RIGHTS_PENDING, "Pending"),
        (RIGHTS_APPROVED, "Approved"),
        (RIGHTS_RESTRICTED, "Restricted"),
        (RIGHTS_EXPIRED, "Expired"),
    ]

    asset_code = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=255)
    folder = models.ForeignKey(
        MediaFolder,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assets",
    )
    provider = models.CharField(
        max_length=32, choices=PROVIDER_CHOICES, default=PROVIDER_CLOUDINARY
    )
    cloudinary_asset_id = models.CharField(
        max_length=128, unique=True, null=True, blank=True
    )
    public_id = models.CharField(max_length=320, blank=True, default="", db_index=True)
    secure_url = models.URLField(max_length=700, blank=True, default="")
    resource_type = models.CharField(
        max_length=16, choices=RESOURCE_CHOICES, default=RESOURCE_IMAGE
    )
    delivery_type = models.CharField(
        max_length=20, choices=DELIVERY_CHOICES, default=DELIVERY_UPLOAD
    )
    version = models.CharField(max_length=40, blank=True, default="")
    format = models.CharField(max_length=24, blank=True, default="")
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    file_size_bytes = models.PositiveBigIntegerField(null=True, blank=True)
    duration_seconds = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    checksum = models.CharField(max_length=128, blank=True, default="", db_index=True)
    original_filename = models.CharField(max_length=255, blank=True, default="")
    alt_text = models.CharField(max_length=255, blank=True, default="")
    title = models.CharField(max_length=255, blank=True, default="")
    description = models.TextField(blank=True, default="")
    copyright_owner = models.CharField(max_length=180, blank=True, default="")
    source_url = models.URLField(max_length=700, blank=True, default="")
    license_type = models.CharField(max_length=80, blank=True, default="")
    usage_rights_status = models.CharField(
        max_length=24, choices=RIGHTS_CHOICES, default=RIGHTS_PENDING
    )
    upload_status = models.CharField(
        max_length=24, choices=UPLOAD_STATUS_CHOICES, default=UPLOAD_PENDING, db_index=True
    )
    verification_status = models.CharField(
        max_length=24, choices=VERIFICATION_CHOICES, default=VERIFICATION_PENDING, db_index=True
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="uploaded_media_assets",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "media_assets"
        ordering = ["-created_at"]
        constraints = [
            *dbc.non_negative("mediaasset", "duration_seconds"),
        ]

    def __str__(self) -> str:
        return f"{self.asset_code} ({self.name})"


class ProductMedia(models.Model):
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.CASCADE, related_name="master_media"
    )
    media_asset = models.ForeignKey(
        MediaAsset, on_delete=models.PROTECT, related_name="product_mappings"
    )
    media_role = models.CharField(max_length=32, choices=MEDIA_ROLE_CHOICES, default="gallery")
    position = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "product_media"
        ordering = ["-is_primary", "position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["product"],
                condition=Q(is_primary=True, is_active=True),
                name="uniq_active_primary_product_media",
            )
        ]

    def __str__(self) -> str:
        return f"{self.product_id}:{self.media_asset.asset_code} ({self.media_role})"


class VariantMedia(models.Model):
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.CASCADE, related_name="master_media"
    )
    media_asset = models.ForeignKey(
        MediaAsset, on_delete=models.PROTECT, related_name="variant_mappings"
    )
    media_role = models.CharField(max_length=32, choices=MEDIA_ROLE_CHOICES, default="gallery")
    position = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "variant_media"
        ordering = ["-is_primary", "position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["variant"],
                condition=Q(is_primary=True, is_active=True),
                name="uniq_active_primary_variant_media",
            )
        ]

    def __str__(self) -> str:
        return f"{self.variant_id}:{self.media_asset.asset_code} ({self.media_role})"


class CategoryMedia(models.Model):
    category = models.ForeignKey(
        "catalog.Category", on_delete=models.CASCADE, related_name="master_media"
    )
    media_asset = models.ForeignKey(
        MediaAsset, on_delete=models.PROTECT, related_name="category_mappings"
    )
    media_role = models.CharField(max_length=32, choices=MEDIA_ROLE_CHOICES, default="primary")
    position = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "category_media"
        ordering = ["-is_primary", "position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["category", "media_role"],
                condition=Q(is_primary=True, is_active=True),
                name="uniq_active_primary_category_media",
            )
        ]

    def __str__(self) -> str:
        return f"{self.category_id}:{self.media_asset.asset_code} ({self.media_role})"


class BrandMedia(models.Model):
    brand = models.ForeignKey(
        "catalog.Brand", on_delete=models.CASCADE, related_name="master_media"
    )
    media_asset = models.ForeignKey(
        MediaAsset, on_delete=models.PROTECT, related_name="brand_mappings"
    )
    media_role = models.CharField(max_length=32, choices=MEDIA_ROLE_CHOICES, default="logo")
    position = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "brand_media"
        ordering = ["-is_primary", "position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["brand", "media_role"],
                condition=Q(is_primary=True, is_active=True),
                name="uniq_active_primary_brand_media",
            )
        ]

    def __str__(self) -> str:
        return f"{self.brand_id}:{self.media_asset.asset_code} ({self.media_role})"


class MediaTransformation(models.Model):
    code = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, default="")
    resource_type = models.CharField(
        max_length=16, choices=MediaAsset.RESOURCE_CHOICES, default=MediaAsset.RESOURCE_IMAGE
    )
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    crop_mode = models.CharField(max_length=32, blank=True, default="fill")
    gravity = models.CharField(max_length=32, blank=True, default="auto")
    quality = models.CharField(max_length=32, blank=True, default="auto")
    output_format = models.CharField(max_length=24, blank=True, default="auto")
    device_pixel_ratio = models.CharField(max_length=16, blank=True, default="auto")
    transformation_parameters = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "media_transformations"
        ordering = ["code"]

    def clean(self) -> None:
        if self.crop_mode not in ALLOWED_CROP_MODES:
            raise ValidationError(f"Unsupported crop_mode: {self.crop_mode}")
        if self.gravity not in ALLOWED_GRAVITIES:
            raise ValidationError(f"Unsupported gravity: {self.gravity}")
        if self.quality not in ALLOWED_QUALITIES:
            raise ValidationError(f"Unsupported quality: {self.quality}")
        if self.output_format not in ALLOWED_FORMATS:
            raise ValidationError(f"Unsupported output_format: {self.output_format}")
        if isinstance(self.transformation_parameters, dict):
            unknown = set(self.transformation_parameters.keys()) - ALLOWED_TRANSFORM_PARAM_KEYS
            if unknown:
                raise ValidationError(
                    f"Disallowed transformation parameters: {', '.join(sorted(unknown))}"
                )

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.code} ({self.width}x{self.height})"


class MediaTag(models.Model):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "media_tags"
        ordering = ["code"]

    def __str__(self) -> str:
        return self.name


class MediaAssetTag(models.Model):
    media_asset = models.ForeignKey(
        MediaAsset, on_delete=models.CASCADE, related_name="asset_tags"
    )
    media_tag = models.ForeignKey(
        MediaTag, on_delete=models.CASCADE, related_name="tagged_assets"
    )

    class Meta:
        db_table = "media_asset_tags"
        constraints = [
            models.UniqueConstraint(
                fields=["media_asset", "media_tag"],
                name="uniq_media_asset_tag",
            )
        ]

    def __str__(self) -> str:
        return f"{self.media_asset.asset_code} -> {self.media_tag.code}"


class MediaUploadHistory(models.Model):
    OP_UPLOAD = "upload"
    OP_REGISTER = "register"
    OP_REPLACE = "replace"
    OP_SYNC = "sync"
    OP_DELETE = "delete"
    OP_CSV_IMPORT = "csv_import"
    OP_RETRY = "retry"
    OPERATION_CHOICES = [
        (OP_UPLOAD, "Upload"),
        (OP_REGISTER, "Register Existing"),
        (OP_REPLACE, "Replace"),
        (OP_SYNC, "Sync"),
        (OP_DELETE, "Delete"),
        (OP_CSV_IMPORT, "CSV Import"),
        (OP_RETRY, "Retry"),
    ]

    STATUS_SUCCESS = "success"
    STATUS_FAILED = "failed"
    STATUS_PENDING = "pending"
    STATUS_CHOICES = [
        (STATUS_SUCCESS, "Success"),
        (STATUS_FAILED, "Failed"),
        (STATUS_PENDING, "Pending"),
    ]

    media_asset = models.ForeignKey(
        MediaAsset,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="upload_history",
    )
    operation = models.CharField(max_length=24, choices=OPERATION_CHOICES)
    previous_public_id = models.CharField(max_length=320, blank=True, default="")
    new_public_id = models.CharField(max_length=320, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    error_message = models.TextField(blank=True, default="")
    request_reference = models.CharField(max_length=120, blank=True, default="")
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="media_upload_histories",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "media_upload_history"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.operation}:{self.status} ({self.new_public_id})"
