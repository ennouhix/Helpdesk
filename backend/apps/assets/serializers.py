from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import UserLightSerializer
from apps.assets.models import Asset, AssetAssignment, AssetHistory, AssetRelation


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
    warranty_expiring_soon = serializers.SerializerMethodField()
    criticality_label = serializers.CharField(source="get_criticality_display", read_only=True)
    relation_count = serializers.SerializerMethodField()
    open_ticket_count = serializers.SerializerMethodField()
    relations = serializers.SerializerMethodField()

    class Meta:
        model = Asset
        fields = [
            "id", "asset_tag", "name", "asset_type", "asset_type_label", "manufacturer", "model",
            "serial_number", "status", "status_label", "criticality", "criticality_label", "vendor",
            "location", "assigned_to", "assigned_to_id",
            "department", "department_name", "purchase_date", "warranty_end", "license_key",
            "license_seats", "license_expires", "license_expiring_soon", "warranty_expiring_soon", "notes",
            "retired_at", "ticket_count", "open_ticket_count", "relation_count", "relations",
            "history", "assignments", "created_at", "updated_at",
        ]
        read_only_fields = ["asset_tag", "status", "retired_at", "created_at", "updated_at", "assigned_to"]

    def get_ticket_count(self, obj):
        annotated = getattr(obj, "ticket_count_ann", None)
        return annotated if annotated is not None else obj.tickets.count()

    def get_open_ticket_count(self, obj):
        annotated = getattr(obj, "open_ticket_count_ann", None)
        if annotated is not None:
            return annotated
        return obj.tickets.exclude(status__in=["resolved", "closed"]).count()

    def get_relation_count(self, obj):
        annotated = getattr(obj, "relation_count_ann", None)
        if annotated is not None:
            return annotated
        return obj.outgoing_relations.count() + obj.incoming_relations.count()

    def get_relations(self, obj):
        return serialize_relations(obj)

    def get_warranty_expiring_soon(self, obj):
        from datetime import date, timedelta

        if not obj.warranty_end:
            return False
        return obj.warranty_end <= date.today() + timedelta(days=30)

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


def serialize_relations(asset):
    """Représentation unifiée des relations sortantes et entrantes d'un actif."""
    rows = []
    for rel in asset.outgoing_relations.all():
        other = rel.related_asset
        rows.append({
            "id": rel.id,
            "direction": "outgoing",
            "relation_type": rel.relation_type,
            "relation_type_label": rel.get_relation_type_display(),
            "other_asset": {
                "id": other.id, "asset_tag": other.asset_tag, "name": other.name,
                "asset_type": other.asset_type, "status": other.status, "criticality": other.criticality,
            },
            "description": f"Cet actif {rel.get_relation_type_display().lower()} {other.asset_tag} — {other.name}",
            "note": rel.note,
            "created_at": rel.created_at,
            "created_by_name": rel.created_by.get_full_name() if rel.created_by else None,
        })
    for rel in asset.incoming_relations.all():
        other = rel.asset
        rows.append({
            "id": rel.id,
            "direction": "incoming",
            "relation_type": rel.relation_type,
            "relation_type_label": rel.get_relation_type_display(),
            "other_asset": {
                "id": other.id, "asset_tag": other.asset_tag, "name": other.name,
                "asset_type": other.asset_type, "status": other.status, "criticality": other.criticality,
            },
            "description": f"{other.asset_tag} — {other.name} {rel.get_relation_type_display().lower()} cet actif",
            "note": rel.note,
            "created_at": rel.created_at,
            "created_by_name": rel.created_by.get_full_name() if rel.created_by else None,
        })
    return rows


def serialize_relation_simple(rel):
    return {
        "id": rel.id,
        "relation_type": rel.relation_type,
        "relation_type_label": rel.get_relation_type_display(),
        "note": rel.note,
        "created_at": rel.created_at,
    }
