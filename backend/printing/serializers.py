from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from printing.models import (
    DesignRevision,
    ModelConfiguration,
    ModelFile,
    PersonalisedAsset,
    PersonalisedOrder,
    PersonalisedProductType,
    PrintColor,
    PrintDeliveryOption,
    PrinterProfile,
    PrintFinishOption,
    PrintInfillOption,
    PrintingStorageSettings,
    PrintLayerHeight,
    PrintMaterial,
)


class InitUploadSerializer(serializers.Serializer):
    original_name = serializers.CharField(max_length=255)
    size_bytes = serializers.IntegerField(min_value=1)
    declared_mime_type = serializers.CharField(
        max_length=128, required=False, allow_blank=True, default=""
    )


class ModelFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = ModelFile
        fields = [
            "id",
            "original_name",
            "size_bytes",
            "format",
            "declared_mime_type",
            "status",
            "rejection_reason",
            "manual_review_required",
            "analysis_status",
            "analysis_result",
            "analysis_error",
            "analyzed_at",
            "checksum_sha256",
            "expires_at",
            "uploaded_at",
            "created_at",
        ]
        read_only_fields = fields


class PrinterProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrinterProfile
        fields = [
            "id",
            "name",
            "build_volume_x_mm",
            "build_volume_y_mm",
            "build_volume_z_mm",
            "is_active",
            "notes",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]


class PrintMaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrintMaterial
        fields = [
            "id",
            "name",
            "code",
            "description",
            "note",
            "density_g_cm3",
            "supports_allowed",
            "is_active",
            "sort_order",
        ]


class PrintColorSerializer(serializers.ModelSerializer):
    material_ids = serializers.PrimaryKeyRelatedField(
        source="materials",
        queryset=PrintMaterial.objects.all(),
        many=True,
        required=False,
    )

    class Meta:
        model = PrintColor
        fields = ["id", "name", "hex_code", "material_ids", "is_active", "sort_order"]


class PrintLayerHeightSerializer(serializers.ModelSerializer):
    material_ids = serializers.PrimaryKeyRelatedField(
        source="materials",
        queryset=PrintMaterial.objects.all(),
        many=True,
        required=False,
    )

    class Meta:
        model = PrintLayerHeight
        fields = [
            "id", "label", "height_mm", "note", "material_ids", "is_active", "sort_order",
        ]


class PrintInfillOptionSerializer(serializers.ModelSerializer):
    material_ids = serializers.PrimaryKeyRelatedField(
        source="materials",
        queryset=PrintMaterial.objects.all(),
        many=True,
        required=False,
    )

    class Meta:
        model = PrintInfillOption
        fields = [
            "id", "label", "percentage", "note", "material_ids", "is_active", "sort_order",
        ]


class PrintFinishOptionSerializer(serializers.ModelSerializer):
    material_ids = serializers.PrimaryKeyRelatedField(
        source="materials",
        queryset=PrintMaterial.objects.all(),
        many=True,
        required=False,
    )

    class Meta:
        model = PrintFinishOption
        fields = ["id", "name", "description", "material_ids", "is_active", "sort_order"]


class PrintDeliveryOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrintDeliveryOption
        fields = ["id", "name", "code", "estimated_days_label", "is_active", "sort_order"]


class ConfigureModelInputSerializer(serializers.Serializer):
    material_id = serializers.IntegerField()
    color_id = serializers.IntegerField()
    layer_height_id = serializers.IntegerField()
    infill_id = serializers.IntegerField()
    finish_id = serializers.IntegerField()
    delivery_option_id = serializers.IntegerField()
    supports_enabled = serializers.BooleanField(default=False)
    quantity = serializers.IntegerField(min_value=1, max_value=1000, default=1)
    scale_percent = serializers.DecimalField(
        max_digits=7, decimal_places=2, min_value=5, max_value=5000, default=Decimal(100)
    )
    notes = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class ModelConfigurationSerializer(serializers.ModelSerializer):
    material_name = serializers.CharField(source="material.name", read_only=True)
    color_name = serializers.CharField(source="color.name", read_only=True)
    layer_height_label = serializers.CharField(source="layer_height.label", read_only=True)
    infill_label = serializers.CharField(source="infill.label", read_only=True)
    finish_name = serializers.CharField(source="finish.name", read_only=True)
    delivery_option_name = serializers.CharField(source="delivery_option.name", read_only=True)

    class Meta:
        model = ModelConfiguration
        fields = [
            "id",
            "model_file",
            "material",
            "material_name",
            "color",
            "color_name",
            "layer_height",
            "layer_height_label",
            "infill",
            "infill_label",
            "finish",
            "finish_name",
            "delivery_option",
            "delivery_option_name",
            "supports_enabled",
            "quantity",
            "scale_percent",
            "scaled_dimensions_mm",
            "fits_any_printer",
            "notes",
            "created_at",
        ]
        read_only_fields = fields


class PersonalisedProductTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PersonalisedProductType
        fields = ["id", "code", "name", "description", "option_schema", "sort_order"]


class PersonalisedAssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = PersonalisedAsset
        fields = ["id", "role", "original_name", "mime_type", "size_bytes", "created_at"]
        read_only_fields = fields


class DesignRevisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DesignRevision
        fields = ["id", "revision_number", "action", "notes", "preview_asset", "created_at"]
        read_only_fields = fields


class PersonalisedOrderSerializer(serializers.ModelSerializer):
    product_type_code = serializers.CharField(source="product_type.code", read_only=True)
    product_type_name = serializers.CharField(source="product_type.name", read_only=True)
    assets = PersonalisedAssetSerializer(many=True, read_only=True)
    revisions = DesignRevisionSerializer(many=True, read_only=True)

    class Meta:
        model = PersonalisedOrder
        fields = [
            "id",
            "order_number",
            "product_type_code",
            "product_type_name",
            "custom_text",
            "option_values",
            "status",
            "approved_at",
            "assets",
            "revisions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class CreatePersonalisedOrderSerializer(serializers.Serializer):
    product_type_code = serializers.SlugField(max_length=40)
    custom_text = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, default=""
    )
    option_values = serializers.JSONField(required=False, default=dict)


class PrintingStorageSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrintingStorageSettings
        fields = [
            "max_file_size_mb",
            "abandoned_upload_retention_hours",
            "completed_upload_retention_days",
            "signed_url_expiry_seconds",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]
