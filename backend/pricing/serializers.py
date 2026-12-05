from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from pricing.models import FinishRate, MaterialRate, PricingConfigVersion, QuantityBreak


class MaterialRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaterialRate
        fields = [
            "material_code",
            "material_name",
            "density_g_per_cm3",
            "rate_per_gram_inr",
            "throughput_cm3_per_hour",
        ]


class FinishRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinishRate
        fields = ["finish_name", "rate_per_unit_inr"]


class QuantityBreakSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuantityBreak
        fields = ["min_quantity", "discount_percent"]


class PricingConfigVersionSerializer(serializers.ModelSerializer):
    material_rates = MaterialRateSerializer(many=True)
    finish_rates = FinishRateSerializer(many=True, required=False, default=list)
    quantity_breaks = QuantityBreakSerializer(many=True, required=False, default=list)

    class Meta:
        model = PricingConfigVersion
        fields = [
            "id",
            "version",
            "is_active",
            "notes",
            "machine_rate_per_hour_inr",
            "electricity_rate_per_hour_inr",
            "depreciation_rate_per_hour_inr",
            "labour_per_unit_inr",
            "packaging_per_unit_inr",
            "wastage_percent",
            "markup_percent",
            "minimum_charge_inr",
            "gst_rate_percent",
            "default_throughput_cm3_per_hour",
            "infill_shell_factor",
            "material_rates",
            "finish_rates",
            "quantity_breaks",
            "created_at",
        ]
        read_only_fields = ["id", "version", "is_active", "created_at"]


class PriceEstimateInputSerializer(serializers.Serializer):
    configuration_id = serializers.UUIDField(required=False)
    volume_cm3 = serializers.DecimalField(
        max_digits=12,
        decimal_places=4,
        min_value=Decimal("0"),
        required=False,
    )
    material_code = serializers.SlugField(max_length=40, required=False)
    infill_percent = serializers.IntegerField(min_value=0, max_value=100, required=False)
    quantity = serializers.IntegerField(min_value=1, max_value=10000, required=False, default=1)
    finish_name = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    shipping_inr = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        default=Decimal("0.00"),
    )
    version = serializers.IntegerField(min_value=1, required=False)

    def validate(self, attrs: dict) -> dict:
        if not attrs.get("configuration_id"):
            required = ("volume_cm3", "material_code", "infill_percent")
            missing = [f for f in required if attrs.get(f) is None]
            if missing:
                raise serializers.ValidationError(
                    f"Provide configuration_id or all of: {', '.join(missing)}."
                )
        return attrs
