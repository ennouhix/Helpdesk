from rest_framework import serializers

from apps.notifications.models import Notification, NotificationPreference


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "title", "message", "kind", "link", "is_read", "created_at"]
        read_only_fields = ["id", "title", "message", "kind", "link", "created_at"]


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    allowed_kinds = serializers.ListField(child=serializers.CharField(), read_only=True)

    class Meta:
        model = NotificationPreference
        fields = ["email_enabled", "in_app_enabled", "muted_kinds", "allowed_kinds", "updated_at"]
        read_only_fields = ["allowed_kinds", "updated_at"]

    def get_allowed_kinds(self, obj):
        return [choice[0] for choice in Notification.KIND_CHOICES]

    def validate_muted_kinds(self, value):
        allowed = {choice[0] for choice in Notification.KIND_CHOICES}
        if not isinstance(value, list):
            raise serializers.ValidationError("Liste de types attendue.")
        cleaned = []
        for kind in value:
            if not isinstance(kind, str) or kind not in allowed:
                raise serializers.ValidationError("Type de notification invalide.")
            if kind not in cleaned:
                cleaned.append(kind)
        return cleaned
