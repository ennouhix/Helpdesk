from rest_framework import serializers

from apps.sla.models import Calendar, Holiday, SLAPolicy


class HolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = Holiday
        fields = ["id", "calendar", "date", "name"]


class CalendarSerializer(serializers.ModelSerializer):
    holidays = HolidaySerializer(many=True, read_only=True)

    class Meta:
        model = Calendar
        fields = ["id", "name", "timezone", "working_days", "start_time", "end_time", "is_default", "holidays"]

    def validate_working_days(self, value):
        if not isinstance(value, list) or any(not isinstance(d, int) or d < 0 or d > 6 for d in value):
            raise serializers.ValidationError("Jours ouvrés invalides (0=lundi … 6=dimanche).")
        return sorted(set(value))

    def validate(self, attrs):
        start = attrs.get("start_time") or getattr(self.instance, "start_time", None)
        end = attrs.get("end_time") or getattr(self.instance, "end_time", None)
        if start and end and end <= start:
            raise serializers.ValidationError({"end_time": "L'heure de fin doit être après l'heure de début."})
        return attrs


class SLAPolicySerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    calendar_name = serializers.CharField(source="calendar.name", read_only=True, default=None)

    class Meta:
        model = SLAPolicy
        fields = [
            "id", "name", "priority", "category", "category_name",
            "response_minutes", "resolution_minutes", "pause_statuses",
            "warn_percent", "calendar", "calendar_name", "is_active", "created_at",
        ]
        read_only_fields = ["created_at"]

    def validate_warn_percent(self, value):
        if value < 1 or value > 100:
            raise serializers.ValidationError("Le seuil doit être entre 1 et 100.")
        return value

    def validate_pause_statuses(self, value):
        allowed = {"pending"}
        if not isinstance(value, list) or any(s not in allowed for s in value):
            raise serializers.ValidationError("Statuts de pause autorisés : 'pending'.")
        return value
