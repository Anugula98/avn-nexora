from __future__ import annotations

from rest_framework import serializers

from labels.models import (
    BarcodeIdentifier,
    LabelJob,
    LabelJobItem,
    LabelPrintEvent,
    LabelTemplate,
    LabelTemplateVersion,
)


class TemplateVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabelTemplateVersion
        fields = [
            "id",
            "version",
            "status",
            "width_mm",
            "height_mm",
            "sheet_config",
            "schema_json",
            "published_at",
            "created_at",
        ]


class TemplateSerializer(serializers.ModelSerializer):
    is_published = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = LabelTemplate
        fields = [
            "is_published",
            "id",
            "code",
            "name",
            "category",
            "width_mm",
            "height_mm",
            "sheet_config",
            "is_system",
            "is_active",
        ]


class TemplateCreateSerializer(serializers.Serializer):
    code = serializers.SlugField(max_length=48)
    name = serializers.CharField(max_length=120)
    category = serializers.ChoiceField(choices=LabelTemplate.CATEGORIES)
    width_mm = serializers.DecimalField(max_digits=6, decimal_places=2)
    height_mm = serializers.DecimalField(max_digits=6, decimal_places=2)
    sheet_config = serializers.JSONField(required=False)
    layout = serializers.JSONField(required=False)


class DraftSerializer(serializers.Serializer):
    layout = serializers.JSONField()
    width_mm = serializers.DecimalField(max_digits=6, decimal_places=2, required=False)
    height_mm = serializers.DecimalField(max_digits=6, decimal_places=2, required=False)
    sheet_config = serializers.JSONField(required=False)


class PreviewSerializer(serializers.Serializer):
    layout = serializers.JSONField(required=False)
    sample = serializers.DictField(child=serializers.CharField(allow_blank=True), required=False)


class JobItemInputSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField(min_value=1)
    copies = serializers.IntegerField(min_value=1, max_value=5000, default=1)
    extra = serializers.DictField(child=serializers.CharField(allow_blank=True), required=False)


class JobCreateSerializer(serializers.Serializer):
    template_code = serializers.SlugField()
    items = JobItemInputSerializer(many=True)
    declarations = serializers.DictField(
        child=serializers.CharField(allow_blank=True), required=False
    )


class PrintOptionsSerializer(serializers.Serializer):
    """Query options for print and reprint. (``format`` is reserved by DRF, hence ``output``.)"""

    output = serializers.ChoiceField(choices=["pdf", "zpl"], default="pdf")
    dpi = serializers.ChoiceField(choices=[203, 300, 600], default=203)


class ReprintSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)


class JobItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabelJobItem
        fields = ["variant_id", "copies", "data_snapshot"]


class PrintEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabelPrintEvent
        fields = ["action", "copies_total", "output", "reason", "performed_by", "created_at"]


class JobSerializer(serializers.ModelSerializer):
    template = serializers.CharField(source="template_version.template.code")
    template_version_number = serializers.IntegerField(source="template_version.version")
    items = JobItemSerializer(many=True, read_only=True)
    events = PrintEventSerializer(many=True, read_only=True)

    class Meta:
        model = LabelJob
        fields = [
            "id",
            "job_number",
            "status",
            "template",
            "template_version_number",
            "declarations",
            "warnings",
            "created_at",
            "items",
            "events",
        ]


class BarcodeAssignSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField(min_value=1)
    barcode_type = serializers.ChoiceField(choices=BarcodeIdentifier.TYPES, default="ean13")
    value = serializers.CharField(max_length=64, required=False, allow_blank=False)
    make_primary = serializers.BooleanField(default=True)
    source = serializers.ChoiceField(  # type: ignore[assignment]
        choices=BarcodeIdentifier.SOURCES, default=BarcodeIdentifier.SOURCE_GENERATED
    )


class LabelVariableSerializer(serializers.Serializer):
    """A name that may appear between {{ }} in a layout."""

    name = serializers.CharField()
    # "label" is also an attribute of DRF's Field in the type stubs; the field name is the API's.
    label = serializers.CharField()  # type: ignore[assignment]
    sample = serializers.CharField(allow_blank=True)


class VariantChoiceSerializer(serializers.Serializer):
    """A variant offered by the variant picker on the print screens."""

    id = serializers.IntegerField()
    sku = serializers.CharField()
    product_name = serializers.CharField()
    variant_name = serializers.CharField()
    brand_name = serializers.CharField()
    is_active = serializers.BooleanField()
    barcode = serializers.CharField()


class BarcodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = BarcodeIdentifier
        fields = ["id", "variant_id", "barcode_type", "value", "is_primary", "is_active", "source"]


class JobListSerializer(serializers.ModelSerializer):
    template = serializers.CharField(source="template_version.template.code")
    labels = serializers.SerializerMethodField()

    class Meta:
        model = LabelJob
        fields = ["id", "job_number", "status", "template", "labels", "created_at"]

    def get_labels(self, obj: LabelJob) -> int:
        return sum(item.copies for item in obj.items.all())
