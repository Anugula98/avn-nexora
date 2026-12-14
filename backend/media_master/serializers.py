from __future__ import annotations

from rest_framework import serializers

from media_master.models import (
    MediaAsset,
)


class MediaAssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaAsset
        fields = [
            "id",
            "asset_code",
            "name",
            "provider",
            "cloudinary_asset_id",
            "public_id",
            "secure_url",
            "resource_type",
            "delivery_type",
            "version",
            "format",
            "width",
            "height",
            "file_size_bytes",
            "duration_seconds",
            "checksum",
            "original_filename",
            "alt_text",
            "title",
            "description",
            "copyright_owner",
            "source_url",
            "license_type",
            "usage_rights_status",
            "upload_status",
            "verification_status",
            "is_active",
            "created_at",
            "updated_at",
        ]
