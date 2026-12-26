from rest_framework import serializers

from apps.accounts.models import Team, User
from apps.accounts.serializers import UserLightSerializer
from apps.assets.models import Asset
from apps.catalog.models import Service
from apps.catalog.serializers import ServiceFieldSerializer
from apps.sla.services import sla_state
from apps.tickets.models import (
    CSAT,
    Category,
    Ticket,
    TicketAttachment,
    TicketComment,
    TicketHistory,
    TicketRelation,
)


class CategorySerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None)
    default_team_name = serializers.CharField(source="default_team.name", read_only=True, default=None)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "description", "parent", "parent_name", "default_team", "default_team_name", "full_name"]
        read_only_fields = ["full_name"]

    def validate(self, attrs):
        parent = attrs.get("parent", getattr(self.instance, "parent", None))
        if self.instance and parent and parent.pk == self.instance.pk:
            raise serializers.ValidationError({"parent": "Une catégorie ne peut pas être son propre parent."})
        if self.instance and parent and parent.parent_id == self.instance.pk:
            raise serializers.ValidationError({"parent": "Profondeur maximale : un seul niveau de sous-catégorie."})
        return attrs


def _ticket_base_fields():
    return [
        "id", "number", "title", "description", "type", "category", "subcategory",
        "priority", "urgency", "impact", "criticality", "is_major", "status", "requester", "assignee", "team",
        "problem", "change", "service", "service_data", "approval_status", "approval_note",
        "approved_by", "approved_at", "assets", "source", "tags", "merged_into",
        "created_at", "updated_at", "first_response_at", "resolved_at", "closed_at",
        "sla_policy", "response_due_at", "resolution_due_at", "sla_paused_at", "sla_paused_seconds",
        "response_breached", "resolution_breached", "reopened_count", "satisfaction_score",
    ]


class TicketListSerializer(serializers.ModelSerializer):
    requester = UserLightSerializer(read_only=True)
    assignee = UserLightSerializer(read_only=True)
    category_name = serializers.SerializerMethodField()
    subcategory_name = serializers.CharField(source="subcategory.name", read_only=True, default=None)
    team_name = serializers.CharField(source="team.name", read_only=True, default=None)
    merged_into_number = serializers.CharField(source="merged_into.number", read_only=True, default=None)
    is_overdue = serializers.SerializerMethodField()
    attachment_count = serializers.SerializerMethodField()
    comment_count = serializers.SerializerMethodField()
    requester_department = serializers.SerializerMethodField()
    service_name = serializers.CharField(source="service.name", read_only=True, default=None)

    class Meta:
        model = Ticket
        fields = [
            "id", "number", "title", "type", "priority", "criticality", "is_major", "status", "category_name",
            "subcategory_name", "team_name", "requester", "requester_department", "assignee", "created_at",
            "service", "service_name", "approval_status",
            "updated_at", "response_due_at", "resolution_due_at", "sla_paused_at",
            "response_breached", "resolution_breached", "is_overdue", "tags",
            "satisfaction_score", "merged_into_number", "reopened_count",
            "attachment_count", "comment_count",
        ]

    def get_category_name(self, obj):
        return obj.category.full_name if obj.category else None

    def get_requester_department(self, obj):
        dept = getattr(obj.requester, "department", None) if obj.requester else None
        return dept.name if dept else None

    def get_is_overdue(self, obj):
        from django.utils import timezone

        if obj.resolution_breached:
            return True
        if obj.resolved_at or not obj.resolution_due_at:
            return False
        return obj.resolution_due_at < timezone.now()

    def get_attachment_count(self, obj):
        count = getattr(obj, "attachment_count", None)
        return count if count is not None else obj.attachments.count()

    def get_comment_count(self, obj):
        count = getattr(obj, "comment_count", None)
        return count if count is not None else obj.comments.count()


class CommentSerializer(serializers.ModelSerializer):
    author = UserLightSerializer(read_only=True)
    attachments = serializers.SerializerMethodField()

    class Meta:
        model = TicketComment
        fields = ["id", "ticket", "author", "body", "is_internal", "created_at", "attachments"]
        read_only_fields = ["ticket", "author", "created_at"]

    def get_attachments(self, obj):
        return AttachmentSerializer(obj.attachments.all(), many=True).data


class AttachmentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source="uploaded_by.get_full_name", read_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = TicketAttachment
        fields = ["id", "ticket", "comment", "filename", "content_type", "size", "uploaded_by_name", "created_at", "download_url"]

    def get_download_url(self, obj):
        return f"/api/v1/attachments/{obj.pk}/download/"


class HistorySerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = TicketHistory
        fields = ["id", "actor_name", "action", "field", "old_value", "new_value", "created_at"]

    def get_actor_name(self, obj):
        return obj.actor.get_full_name() if obj.actor else "Système"


class RelationSerializer(serializers.ModelSerializer):
    from_number = serializers.CharField(source="from_ticket.number", read_only=True)
    to_number = serializers.CharField(source="to_ticket.number", read_only=True)
    to_title = serializers.CharField(source="to_ticket.title", read_only=True)

    class Meta:
        model = TicketRelation
        fields = ["id", "from_ticket", "from_number", "to_ticket", "to_number", "to_title", "relation_type", "created_at"]


class CSATSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.get_full_name", read_only=True, default=None)

    class Meta:
        model = CSAT
        fields = ["id", "ticket", "user_name", "score", "comment", "created_at"]


class TicketDetailSerializer(serializers.ModelSerializer):
    requester = UserLightSerializer(read_only=True)
    assignee = UserLightSerializer(read_only=True)
    category_name = serializers.SerializerMethodField()
    subcategory_name = serializers.CharField(source="subcategory.name", read_only=True, default=None)
    team_name = serializers.CharField(source="team.name", read_only=True, default=None)
    sla = serializers.SerializerMethodField()
    is_overdue = serializers.SerializerMethodField()
    merged_into_number = serializers.CharField(source="merged_into.number", read_only=True, default=None)
    comments = serializers.SerializerMethodField()
    attachments = serializers.SerializerMethodField()
    history = HistorySerializer(many=True, read_only=True)
    relations = serializers.SerializerMethodField()
    assets_info = serializers.SerializerMethodField()
    csat = CSATSerializer(read_only=True)
    merged_ticket_numbers = serializers.SerializerMethodField()
    requester_department = serializers.SerializerMethodField()
    service_name = serializers.CharField(source="service.name", read_only=True, default=None)
    service_fields = serializers.SerializerMethodField()
    approved_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = _ticket_base_fields() + [
            "requester", "requester_department", "assignee", "category_name", "subcategory_name", "team_name",
            "service_name", "service_fields", "approved_by_name",
            "sla", "is_overdue", "merged_into_number", "comments", "attachments",
            "history", "relations", "assets_info", "csat", "merged_ticket_numbers",
        ]

    def get_category_name(self, obj):
        return obj.category.full_name if obj.category else None

    def get_requester_department(self, obj):
        dept = getattr(obj.requester, "department", None) if obj.requester else None
        return dept.name if dept else None

    def get_service_fields(self, obj):
        if not obj.service_id:
            return []
        return ServiceFieldSerializer(obj.service.fields.all(), many=True).data

    def get_approved_by_name(self, obj):
        return obj.approved_by.get_full_name() if obj.approved_by else None

    def get_sla(self, obj):
        return sla_state(obj)

    def get_is_overdue(self, obj):
        from django.utils import timezone

        if obj.resolution_breached:
            return True
        if obj.resolved_at or not obj.resolution_due_at:
            return False
        return obj.resolution_due_at < timezone.now()

    def _can_see_internal(self):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False
        from apps.core.permissions import user_has_perm

        return user_has_perm(user, "ticket.view_all")

    def get_comments(self, obj):
        # Utilise le cache de prefetch (author et attachments préchargés)
        comments = list(obj.comments.all())
        if not self._can_see_internal():
            comments = [c for c in comments if not c.is_internal]
        return CommentSerializer(comments, many=True).data

    def get_attachments(self, obj):
        attachments = list(obj.attachments.all())
        if not self._can_see_internal():
            # côté demandeur, uniquement les pièces jointes non rattachées à une note interne
            attachments = [
                a for a in attachments
                if a.comment_id is None or (a.comment and not a.comment.is_internal)
            ]
        return AttachmentSerializer(attachments, many=True).data

    def get_relations(self, obj):
        out = RelationSerializer(obj.outgoing_relations.all(), many=True).data
        inc = RelationSerializer(obj.incoming_relations.all(), many=True).data
        return {"outgoing": out, "incoming": inc}

    def get_assets_info(self, obj):
        return [{"id": a.id, "asset_tag": a.asset_tag, "name": a.name, "asset_type": a.asset_type} for a in obj.assets.all()]

    def get_merged_ticket_numbers(self, obj):
        return [t.number for t in obj.merged_tickets.all()]


class TicketCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=240, min_length=3)
    description = serializers.CharField(min_length=5)
    type = serializers.ChoiceField(choices=["incident", "request", "problem", "change"], default="incident")
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all(), required=False, allow_null=True)
    subcategory = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all(), required=False, allow_null=True)
    priority = serializers.ChoiceField(choices=["low", "normal", "high", "critical"], required=False)
    urgency = serializers.ChoiceField(choices=["low", "normal", "high"], required=False, default="normal")
    impact = serializers.ChoiceField(choices=["low", "normal", "high"], required=False, default="normal")
    criticality = serializers.ChoiceField(choices=["low", "normal", "high", "critical"], required=False)
    service = serializers.PrimaryKeyRelatedField(queryset=Service.objects.filter(is_active=True), required=False, allow_null=True)
    service_data = serializers.JSONField(required=False, default=dict)
    team = serializers.PrimaryKeyRelatedField(queryset=Team.objects.filter(is_active=True), required=False, allow_null=True)
    assignee = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(is_active=True), required=False, allow_null=True)
    assets = serializers.PrimaryKeyRelatedField(queryset=Asset.objects.all(), many=True, required=False)
    tags = serializers.ListField(child=serializers.CharField(max_length=40), required=False)
    auto_assign = serializers.BooleanField(required=False, default=False)
    requester_id = serializers.IntegerField(required=False, write_only=True)

    def validate_title(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Le titre doit contenir au moins 3 caractères.")
        return value

    def validate_tags(self, value):
        from apps.tickets.services import normalize_tags

        return normalize_tags(value)

    def validate(self, attrs):
        cat, sub = attrs.get("category"), attrs.get("subcategory")
        if sub:
            if sub.parent_id is None:
                raise serializers.ValidationError({"subcategory": "La sous-catégorie doit appartenir à une catégorie parente."})
            if cat and sub.parent_id != cat.id:
                raise serializers.ValidationError({"subcategory": "La sous-catégorie n'appartient pas à la catégorie choisie."})
            if not cat:
                attrs["category"] = sub.parent
        return attrs
