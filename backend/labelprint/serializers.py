from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from labelprint.models import LabelPrinter, PrintAgent, PrintTask


class AgentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrintAgent
        fields = ["id", "name", "status", "agent_version", "last_seen_at", "created_at"]


class AgentCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)


class AgentCreatedSerializer(serializers.Serializer):
    agent = AgentSerializer()
    enrolment_code = serializers.CharField()
    expires_in_minutes = serializers.IntegerField()


class LabelPrinterSerializer(serializers.ModelSerializer):
    agent_id = serializers.PrimaryKeyRelatedField(
        source="agent", queryset=PrintAgent.objects.all(), allow_null=True, required=False
    )

    class Meta:
        model = LabelPrinter
        fields = [
            "id",
            "code",
            "name",
            "windows_queue",
            "dpi",
            "media_width_mm",
            "agent_id",
            "is_active",
        ]


class LabelPrinterUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)
    windows_queue = serializers.CharField(max_length=120, required=False)
    dpi = serializers.ChoiceField(choices=LabelPrinter.DPIS, required=False)
    media_width_mm = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=Decimal("0.01"), required=False
    )
    agent_id = serializers.PrimaryKeyRelatedField(
        queryset=PrintAgent.objects.all(), allow_null=True, required=False
    )
    is_active = serializers.BooleanField(required=False)


class TaskCreateSerializer(serializers.Serializer):
    label_job_id = serializers.IntegerField(min_value=1)
    printer_id = serializers.PrimaryKeyRelatedField(queryset=LabelPrinter.objects.all())
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class TaskSerializer(serializers.ModelSerializer):
    """A print order. ``job_number``, ``template`` and ``labels`` come from ``context["jobs"]``
    (``labels.services.job_summaries``); they are "" and 0 when the view did not supply them."""

    printer = serializers.CharField(source="printer.code")
    stuck = serializers.SerializerMethodField()
    job_number = serializers.SerializerMethodField()
    template = serializers.SerializerMethodField()
    labels = serializers.SerializerMethodField()

    class Meta:
        model = PrintTask
        fields = [
            "id",
            "label_job_id",
            "printer",
            "status",
            "dpi",
            "expires_at",
            "sent_at",
            "finished_at",
            "error",
            "created_at",
            "stuck",
            "job_number",
            "template",
            "labels",
        ]

    def _job(self, obj: PrintTask) -> dict:
        return self.context.get("jobs", {}).get(obj.label_job_id, {})

    def get_job_number(self, obj: PrintTask) -> str:
        return str(self._job(obj).get("job_number", ""))

    def get_template(self, obj: PrintTask) -> str:
        return str(self._job(obj).get("template", ""))

    def get_labels(self, obj: PrintTask) -> int:
        return int(self._job(obj).get("labels", 0))

    def get_stuck(self, obj: PrintTask) -> bool:
        from django.utils import timezone

        from labelprint.services import STUCK_AFTER

        return bool(
            obj.status == PrintTask.SENT
            and obj.sent_at
            and obj.sent_at < timezone.now() - STUCK_AFTER
        )


class EnrolSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)
    public_key = serializers.CharField(max_length=64)
    version = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")


class EnrolledSerializer(serializers.Serializer):
    agent_id = serializers.IntegerField()
    server_public_key = serializers.CharField()
    poll_seconds = serializers.IntegerField()


class AgentTaskSerializer(serializers.Serializer):
    """What the agent receives. It verifies ``signature`` over these fields before printing."""

    task_id = serializers.IntegerField()
    printer_code = serializers.CharField()
    windows_queue = serializers.CharField()
    dpi = serializers.IntegerField()
    expires_at = serializers.CharField()
    zpl = serializers.CharField()
    zpl_sha256 = serializers.CharField()
    signature = serializers.CharField()


class AgentResultSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["printed", "failed"])
    error = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class AgentWhoAmISerializer(serializers.Serializer):
    """Read-only answer for ``printagent selftest``. It changes nothing and delivers no orders."""

    agent_id = serializers.IntegerField()
    name = serializers.CharField()
    server_time = serializers.CharField()
    printers = serializers.ListField(child=serializers.DictField())
