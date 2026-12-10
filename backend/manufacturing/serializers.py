from __future__ import annotations

from decimal import Decimal

from drf_spectacular.utils import extend_schema_field, inline_serializer
from rest_framework import serializers

from manufacturing.models import MaintenanceLog, Printer, PrintJob, PrintJobEvent, Spool
from manufacturing.services import suggest_compatible_printer


class MaintenanceLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaintenanceLog
        fields = [
            "id",
            "maintenance_type",
            "notes",
            "performed_at",
            "next_due_at",
            "created_at",
        ]
        read_only_fields = ["id", "performed_at", "created_at"]


class PrinterSerializer(serializers.ModelSerializer):
    maintenance_logs = MaintenanceLogSerializer(many=True, read_only=True)

    class Meta:
        model = Printer
        fields = [
            "id",
            "name",
            "model_name",
            "build_volume_x_mm",
            "build_volume_y_mm",
            "build_volume_z_mm",
            "nozzle_sizes_mm",
            "supported_materials",
            "status",
            "maintenance_interval_days",
            "next_maintenance_due_at",
            "notes",
            "is_active",
            "maintenance_logs",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "maintenance_logs", "created_at", "updated_at"]


class SpoolSerializer(serializers.ModelSerializer):
    remaining_weight_g = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
    )

    class Meta:
        model = Spool
        fields = [
            "id",
            "spool_code",
            "material_code",
            "color_name",
            "starting_weight_g",
            "remaining_weight_g",
            "low_weight_threshold_g",
            "supplier_name",
            "batch_number",
            "inventory_variant_id",
            "inventory_warehouse_id",
            "inventory_movement_id",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "inventory_movement_id", "created_at", "updated_at"]


class PrintJobEventSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, default="")

    class Meta:
        model = PrintJobEvent
        fields = ["id", "from_status", "to_status", "action", "actor_email", "notes", "created_at"]
        read_only_fields = fields


class PrintJobSerializer(serializers.ModelSerializer):
    assigned_printer_name = serializers.CharField(
        source="assigned_printer.name", read_only=True, default=""
    )
    suggested_printer = serializers.SerializerMethodField()
    events = PrintJobEventSerializer(many=True, read_only=True)

    class Meta:
        model = PrintJob
        fields = [
            "id",
            "job_number",
            "source_type",
            "order_id",
            "quote_id",
            "personalised_order_id",
            "parent_job",
            "model_file_id",
            "material_code",
            "color_name",
            "settings_snapshot",
            "priority",
            "due_at",
            "assigned_printer",
            "assigned_printer_name",
            "assigned_operator",
            "assigned_spool",
            "suggested_printer",
            "status",
            "started_at",
            "completed_at",
            "failure_reason",
            "wasted_grams",
            "estimated_time_hours",
            "actual_time_hours",
            "estimated_grams",
            "actual_grams",
            "events",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    @extend_schema_field(
        inline_serializer(
            "SuggestedPrinter",
            fields={"id": serializers.CharField(), "name": serializers.CharField()},
            allow_null=True,
        )
    )
    def get_suggested_printer(self, obj: PrintJob) -> dict[str, str] | None:
        suggested = suggest_compatible_printer(obj)
        if suggested is None:
            return None
        return {"id": str(suggested.id), "name": suggested.name}


class AssignPrintJobSerializer(serializers.Serializer):
    printer_id = serializers.UUIDField()
    operator_id = serializers.IntegerField(required=False, allow_null=True)
    priority = serializers.IntegerField(min_value=1, max_value=5, required=False)
    due_at = serializers.DateTimeField(required=False, allow_null=True)


class StartPrintJobSerializer(serializers.Serializer):
    spool_id = serializers.UUIDField(required=False, allow_null=True)
    started_at = serializers.DateTimeField(required=False, allow_null=True)


class CompletePrintJobSerializer(serializers.Serializer):
    actual_grams = serializers.DecimalField(
        max_digits=10,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )
    actual_time_hours = serializers.DecimalField(
        max_digits=10,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )
    completed_at = serializers.DateTimeField(required=False, allow_null=True)
    spool_id = serializers.UUIDField(required=False, allow_null=True)


class FailPrintJobSerializer(serializers.Serializer):
    failure_reason = serializers.CharField(max_length=500)
    wasted_grams = serializers.DecimalField(
        max_digits=10,
        decimal_places=4,
        min_value=Decimal("0.0000"),
        default=Decimal("0.0000"),
    )
    spool_id = serializers.UUIDField(required=False, allow_null=True)


class InspectPrintJobSerializer(serializers.Serializer):
    passed = serializers.BooleanField()
    checklist_results = serializers.JSONField(required=False, default=dict)
    notes = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class PackPrintJobSerializer(serializers.Serializer):
    checklist_results = serializers.JSONField(required=False, default=dict)
    package_weight_grams = serializers.IntegerField(min_value=1, default=500)
    dimensions_cm = serializers.CharField(max_length=40, default="20x20x20")
    notes = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
