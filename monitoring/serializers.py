from datetime import datetime

from django.utils import timezone
from drf_spectacular.utils import extend_schema_field, inline_serializer
from rest_framework import serializers

from .models import Alert, Check, Incident, PowerOutage, PowerReport, Service
from .stats import PERIODS, uptime_by_period

UPTIME_SCHEMA = inline_serializer(
    name="Uptime",
    fields={name: serializers.FloatField(allow_null=True) for name in PERIODS},
)


class ServiceSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    response_time_ms = serializers.SerializerMethodField()
    last_checked_at = serializers.SerializerMethodField()
    uptime_7d = serializers.SerializerMethodField()
    uptime = serializers.SerializerMethodField()

    class Meta:
        model = Service
        fields = [
            "id",
            "name",
            "slug",
            "url",
            "description",
            "is_active",
            "status",
            "response_time_ms",
            "last_checked_at",
            "uptime_7d",
            "uptime",
        ]

    # Остання перевірка й uptime потрібні кільком полям, тому рахуються один раз
    # на сервіс і запам'ятовуються на об'єкті: 2 запити до бази замість 6.
    def cached_last_check(self, obj):
        if not hasattr(obj, "_last_check"):
            obj._last_check = obj.checks.first()
        return obj._last_check

    def cached_uptime(self, obj):
        if not hasattr(obj, "_uptime"):
            obj._uptime = uptime_by_period(obj)
        return obj._uptime

    def get_status(self, obj) -> str:
        last_check = self.cached_last_check(obj)
        if last_check is None:
            return "unknown"
        return "up" if last_check.is_up else "down"

    def get_response_time_ms(self, obj) -> int | None:
        last_check = self.cached_last_check(obj)
        return last_check.response_time_ms if last_check else None

    def get_last_checked_at(self, obj) -> datetime | None:
        last_check = self.cached_last_check(obj)
        return last_check.checked_at if last_check else None

    def get_uptime_7d(self, obj) -> float | None:
        return self.cached_uptime(obj)["7d"]

    @extend_schema_field(UPTIME_SCHEMA)
    def get_uptime(self, obj):
        return self.cached_uptime(obj)


class CheckSerializer(serializers.ModelSerializer):
    class Meta:
        model = Check
        fields = ["checked_at", "is_up", "status_code", "response_time_ms"]


class PowerOutageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PowerOutage
        fields = ["id", "group", "started_at", "finished_at"]

    def validate(self, data):
        group = data.get("group", getattr(self.instance, "group", None))
        started_at = data.get("started_at", getattr(self.instance, "started_at", None))
        finished_at = data.get(
            "finished_at", getattr(self.instance, "finished_at", None)
        )

        if finished_at <= started_at:
            raise serializers.ValidationError(
                {"finished_at": "Кінець відключення має бути пізніше за початок."}
            )

        overlapping = PowerOutage.objects.filter(
            group=group,
            started_at__lt=finished_at,
            finished_at__gt=started_at,
        )
        if self.instance is not None:
            overlapping = overlapping.exclude(pk=self.instance.pk)

        existing = overlapping.first()
        if existing is not None:
            raise serializers.ValidationError(
                f"Для групи {group} у цей час уже є відключення "
                f"(id {existing.id}). Змініть час або відредагуйте наявний запис."
            )

        return data


class IncidentSerializer(serializers.ModelSerializer):
    services = serializers.SlugRelatedField(
        many=True,
        slug_field="slug",
        queryset=Service.objects.all(),
        allow_empty=False,
    )

    class Meta:
        model = Incident
        fields = [
            "id",
            "title",
            "description",
            "started_at",
            "resolved_at",
            "source_url",
            "services",
        ]

    def validate(self, data):
        started_at = data.get("started_at", getattr(self.instance, "started_at", None))
        resolved_at = data.get(
            "resolved_at", getattr(self.instance, "resolved_at", None)
        )

        if resolved_at is not None and resolved_at < started_at:
            raise serializers.ValidationError(
                {"resolved_at": "Час завершення не може бути раніше за початок."}
            )

        return data


class AlertSerializer(serializers.ModelSerializer):
    duration_minutes = serializers.SerializerMethodField()

    class Meta:
        model = Alert
        fields = [
            "id",
            "alert_type",
            "alert_level",
            "started_at",
            "finished_at",
            "duration_minutes",
        ]

    def get_duration_minutes(self, obj) -> int:
        end = obj.finished_at or timezone.now()
        return int((end - obj.started_at).total_seconds() // 60)


class PowerReportSerializer(serializers.ModelSerializer):
    user = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = PowerReport
        fields = [
            "id",
            "user",
            "group",
            "comment",
            "status",
            "reviewed_at",
            "created_at",
        ]
        read_only_fields = ["status", "reviewed_at", "created_at"]


class PowerReportStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=PowerReport.STATUS_CHOICES)
