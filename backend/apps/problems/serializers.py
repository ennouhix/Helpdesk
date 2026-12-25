from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import UserLightSerializer
from apps.problems.models import Problem


class ProblemSerializer(serializers.ModelSerializer):
    owner = UserLightSerializer(read_only=True)
    owner_id = serializers.PrimaryKeyRelatedField(
        source="owner", queryset=User.objects.filter(is_active=True), required=False, allow_null=True,
    )
    category_name = serializers.SerializerMethodField()
    incident_count = serializers.SerializerMethodField()
    incidents = serializers.SerializerMethodField()

    class Meta:
        model = Problem
        fields = [
            "id", "number", "title", "description", "status", "priority", "category",
            "category_name", "owner", "owner_id", "root_cause", "workaround", "permanent_fix",
            "is_published", "created_at", "updated_at", "resolved_at", "incident_count", "incidents",
        ]
        read_only_fields = ["number", "created_at", "updated_at", "resolved_at", "owner", "created_by"]

    def get_category_name(self, obj):
        return obj.category.full_name if obj.category else None

    def get_incident_count(self, obj):
        return obj.tickets.count()

    def get_incidents(self, obj):
        return [
            {"id": t.id, "number": t.number, "title": t.title, "status": t.status, "priority": t.priority}
            for t in obj.tickets.all().only("id", "number", "title", "status", "priority")
        ]

    def validate_title(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError("Titre trop court.")
        return value.strip()
