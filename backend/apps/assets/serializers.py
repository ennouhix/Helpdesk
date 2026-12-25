from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import UserLightSerializer
from apps.assets.models import Asset, AssetAssignment, AssetHistory


class AssetHistorySerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AssetHistory
        fields = ["id", "actor_name", "action", "note", "created_at"]

    def get_actor_name(self, obj):
        return obj.actor.get_full_name() if obj.actor else "Système"


class AssetAssignmentSerializer(serializers.ModelSerializer):
    user = UserLightSerializer(read_only=True)

    class Meta:
        model = AssetAssignment
        fields = ["id", "user", "assigned_at", "unassigned_at", "note"]


class AssetSerializer(serializers.ModelSerializer):
    assigned_to = UserLightSerializer(read_only=True)
    assigned_to_id = serializers.PrimaryKeyRelatedField(
        source="assigned_to", queryset=User.objects.filter(is_active=True), required=False, allow_null=True,
    )
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    asset_type_label = serializers.CharField(source="get_asset_type_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    ticket_count = serializers.SerializerMethodField()
    history = AssetHistorySerializer(many=True, read_only=True)
    assignments = AssetAssignmentSerializer(many=True, read_only=True)
    license_expiring_soon = serializers.SerializerMethodField()

    class Meta:
        model = Asset
        fields = [
            "id", "asset_tag", "name", "asset_type", "asset_type_label", "manufacturer", "model",
            "serial_number", "status", "status_label", "location", "assigned_to", "assigned_to_id",
            "department", "department_name", "purchase_date", "warranty_end", "license_key",
            "license_seats", "license_expires", "license_expiring_soon", "notes",
            "ticket_count", "history", "assignments", "created_at", "updated_at",
        ]
        read_only_fields = ["asset_tag", "created_at", "updated_at", "assigned_to"]

    def get_ticket_count(self, obj):
        return obj.tickets.count()

    def get_license_expiring_soon(self, obj):
        from datetime import date, timedelta

        if not obj.license_expires:
            return False
        return obj.license_expires <= date.today() + timedelta(days=30)

    def validate(self, attrs):
        serial_number = attrs.get("serial_number", getattr(self.instance, "serial_number", None))
        if not serial_number:
            attrs["serial_number"] = None
        asset_type = attrs.get("asset_type", getattr(self.instance, "asset_type", "computer"))
        if asset_type != "software":
            # les numéros de série restent optionnels pour tous ; unicité gérée par la base
            pass
        return attrs
