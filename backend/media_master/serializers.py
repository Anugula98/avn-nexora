from __future__ import annotations

from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers

from media_master.models import (
    BrandMedia,
    CategoryMedia,
    MediaAsset,
    MediaAssetTag,
    MediaFolder,
    MediaTag,
    MediaTransformation,
    MediaUploadHistory,
    ProductMedia,
    VariantMedia,
)


class MediaFolderSerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaFolder
        fields = "__all__"


class MediaAssetSerializer(serializers.ModelSerializer):
    folder_path = serializers.CharField(source="folder.folder_path", read_only=True)

    class Meta:
        model = MediaAsset
        fields = [
            "id",
            "asset_code",
            "name",
            "folder",
            "folder_path",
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


# catalog.serializers.ProductMediaSerializer already owns the "ProductMedia" schema component.
@extend_schema_serializer(component_name="MediaMasterProductMedia")
class ProductMediaSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="media_asset.asset_code", read_only=True)
    secure_url = serializers.CharField(source="media_asset.secure_url", read_only=True)

    class Meta:
        model = ProductMedia
        fields = [
            "id",
            "product",
            "media_asset",
            "asset_code",
            "secure_url",
            "media_role",
            "position",
            "is_primary",
            "is_active",
            "created_at",
            "updated_at",
        ]


class VariantMediaSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="media_asset.asset_code", read_only=True)
    secure_url = serializers.CharField(source="media_asset.secure_url", read_only=True)

    class Meta:
        model = VariantMedia
        fields = [
            "id",
            "variant",
            "media_asset",
            "asset_code",
            "secure_url",
            "media_role",
            "position",
            "is_primary",
            "is_active",
            "created_at",
            "updated_at",
        ]


class CategoryMediaSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="media_asset.asset_code", read_only=True)
    secure_url = serializers.CharField(source="media_asset.secure_url", read_only=True)

    class Meta:
        model = CategoryMedia
        fields = [
            "id",
            "category",
            "media_asset",
            "asset_code",
            "secure_url",
            "media_role",
            "position",
            "is_primary",
            "is_active",
        ]


class BrandMediaSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="media_asset.asset_code", read_only=True)
    secure_url = serializers.CharField(source="media_asset.secure_url", read_only=True)

    class Meta:
        model = BrandMedia
        fields = [
            "id",
            "brand",
            "media_asset",
            "asset_code",
            "secure_url",
            "media_role",
            "position",
            "is_primary",
            "is_active",
        ]


class MediaTransformationSerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaTransformation
        fields = "__all__"


class MediaTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaTag
        fields = "__all__"


class MediaAssetTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaAssetTag
        fields = "__all__"


class MediaUploadHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaUploadHistory
        fields = "__all__"
