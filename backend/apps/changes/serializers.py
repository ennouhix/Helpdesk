from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import UserLightSerializer
from apps.changes.models import CABMeeting, ChangeApproval, ChangeRequest


class ChangeApprovalSerializer(serializers.ModelSerializer):
    approver = UserLightSerializer(read_only=True)

    class Meta:
        model = ChangeApproval
        fields = ["id", "approver", "decision", "comment", "requested_at", "decided_at"]


class ChangeRequestSerializer(serializers.ModelSerializer):
    requester = UserLightSerializer(read_only=True)
    implementer = UserLightSerializer(read_only=True)
    implementer_id = serializers.PrimaryKeyRelatedField(
        source="implementer", queryset=User.objects.filter(is_active=True), required=False, allow_null=True
    )
    category_name = serializers.SerializerMethodField()
    approvals = ChangeApprovalSerializer(many=True, read_only=True)
    cab_title = serializers.CharField(source="cab_meeting.title", read_only=True, default=None)
    approvals_summary = serializers.SerializerMethodField()
    linked_ticket_numbers = serializers.SerializerMethodField()

    class Meta:
        model = ChangeRequest
        fields = [
            "id", "number", "title", "description", "change_type", "status", "risk_level",
            "risk_analysis", "impact_description", "implementation_plan", "rollback_plan",
            "planned_start", "planned_end", "actual_start", "actual_end",
            "requester", "implementer", "implementer_id", "category", "category_name",
            "cab_meeting", "cab_title", "approvals", "approvals_summary", "linked_ticket_numbers",
            "created_at", "updated_at",
        ]
        read_only_fields = ["number", "status", "actual_start", "actual_end", "created_at", "updated_at", "requester"]

    def get_category_name(self, obj):
        return obj.category.full_name if obj.category else None

    def get_approvals_summary(self, obj):
        approvals = list(obj.approvals.all())
        return {
            "total": len(approvals),
            "pending": sum(1 for a in approvals if a.decision == "pending"),
            "approved": sum(1 for a in approvals if a.decision == "approved"),
            "rejected": sum(1 for a in approvals if a.decision == "rejected"),
        }

    def get_linked_ticket_numbers(self, obj):
        return list(obj.tickets.values_list("number", flat=True))

    def validate(self, attrs):
        start = attrs.get("planned_start", getattr(self.instance, "planned_start", None))
        end = attrs.get("planned_end", getattr(self.instance, "planned_end", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"planned_end": "La fin planifiée doit être après le début."})
        return attrs


class CABMeetingSerializer(serializers.ModelSerializer):
    change_count = serializers.SerializerMethodField()
    changes = serializers.SerializerMethodField()

    class Meta:
        model = CABMeeting
        fields = ["id", "title", "date", "notes", "change_count", "changes", "created_at"]

    def get_change_count(self, obj):
        return obj.changes.count()

    def get_changes(self, obj):
        return [{"id": c.id, "number": c.number, "title": c.title, "status": c.status} for c in obj.changes.all()]
