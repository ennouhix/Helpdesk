from django.contrib.auth.password_validation import validate_password
from django.db.models import Count, Q
from rest_framework import serializers

from apps.accounts.models import (
    AgentProfile,
    Department,
    Skill,
    Team,
    TeamMembership,
    User,
)
from apps.tickets.models import Category

OPEN_STATUSES = ["new", "qualification", "open", "assigned", "in_progress", "pending"]


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name"]


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ["id", "name"]


class UserLightSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "name", "role"]


class UserSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="get_full_name", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    skills = SkillSerializer(many=True, read_only=True)
    skill_ids = serializers.PrimaryKeyRelatedField(
        source="skills", many=True, queryset=Skill.objects.all(), write_only=True, required=False
    )
    permissions = serializers.SerializerMethodField()
    agent_profile = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "name", "role",
            "department", "department_name", "phone", "job_title",
            "skills", "skill_ids", "is_active", "mfa_enabled", "date_joined",
            "permissions", "agent_profile",
        ]
        read_only_fields = ["date_joined", "mfa_enabled", "permissions"]

    def get_permissions(self, obj):
        from apps.core.permissions import permissions_for

        perms = permissions_for(obj.role)
        return ["*"] if "*" in perms else sorted(perms)

    def get_agent_profile(self, obj):
        try:
            p = obj.agent_profile
        except AgentProfile.DoesNotExist:
            return None
        return AgentProfileSerializer(p).data


class UserWriteSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=False, style={"input_type": "password"})
    skill_ids = serializers.PrimaryKeyRelatedField(
        source="skills", many=True, queryset=Skill.objects.all(), required=False
    )

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "role", "department",
            "phone", "job_title", "skills", "skill_ids", "is_active", "password",
        ]
        read_only_fields = ["id"]

    def validate_email(self, value):
        value = value.lower()
        qs = User.objects.filter(email=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Cet email est déjà utilisé.")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        if not self.instance and not attrs.get("password"):
            raise serializers.ValidationError({"password": "Le mot de passe est obligatoire pour un nouvel utilisateur."})
        return attrs

    def create(self, validated):
        password = validated.pop("password", None)
        skills = validated.pop("skills", [])
        user = User(**validated)
        user.set_password(password)
        user.save()
        user.skills.set(skills)
        return user

    def update(self, instance, validated):
        password = validated.pop("password", None)
        skills = validated.pop("skills", None)
        for k, v in validated.items():
            setattr(instance, k, v)
        if password:
            instance.set_password(password)
        instance.save()
        if skills is not None:
            instance.skills.set(skills)
        return instance


class MeSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="get_full_name", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    permissions = serializers.SerializerMethodField()
    team_ids = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "name", "role", "department",
            "department_name", "phone", "job_title", "mfa_enabled", "permissions", "team_ids",
        ]
        read_only_fields = ["email", "role", "mfa_enabled", "permissions", "team_ids"]

    def get_permissions(self, obj):
        from apps.core.permissions import permissions_for

        perms = permissions_for(obj.role)
        return ["*"] if "*" in perms else sorted(perms)

    def get_team_ids(self, obj):
        return list(obj.team_memberships.values_list("team_id", flat=True))


class TeamMembershipSerializer(serializers.ModelSerializer):
    user = UserLightSerializer(read_only=True)

    class Meta:
        model = TeamMembership
        fields = ["id", "user", "is_lead", "joined_at"]


class TeamSerializer(serializers.ModelSerializer):
    members = TeamMembershipSerializer(source="memberships", many=True, read_only=True)
    member_count = serializers.SerializerMethodField()
    open_tickets = serializers.SerializerMethodField()
    default_category_ids = serializers.PrimaryKeyRelatedField(
        source="default_categories", many=True, queryset=Category.objects.all(), required=False
    )

    class Meta:
        model = Team
        fields = [
            "id", "name", "description", "email", "is_active",
            "members", "member_count", "open_tickets", "default_categories", "default_category_ids",
        ]
        read_only_fields = ["default_categories"]

    def get_member_count(self, obj):
        return len(obj.memberships.all())

    def get_open_tickets(self, obj):
        annotated = getattr(obj, "open_tickets_count", None)
        if annotated is not None:
            return annotated
        from apps.tickets.models import Ticket

        return Ticket.objects.filter(team=obj, status__in=OPEN_STATUSES).count()


class AgentProfileSerializer(serializers.ModelSerializer):
    user = UserLightSerializer(read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        source="user", queryset=User.objects.all(), write_only=True
    )
    skills = serializers.SerializerMethodField()
    workload = serializers.SerializerMethodField()
    availability = serializers.CharField(required=False)

    class Meta:
        model = AgentProfile
        fields = [
            "id", "user", "user_id", "level", "availability", "max_open_tickets",
            "shift_start", "shift_end", "skills", "workload",
        ]

    def get_skills(self, obj):
        return [s.name for s in obj.user.skills.all()]

    def get_workload(self, obj):
        if hasattr(obj, "_open_count"):
            return {
                "open": obj._open_count,
                "in_progress": obj._in_progress_count,
                "pending": obj._pending_count,
                "resolved_total": obj._resolved_count,
                "max": obj.max_open_tickets,
            }
        from apps.tickets.models import Ticket

        qs = Ticket.objects.filter(assignee=obj.user)
        return {
            "open": qs.filter(status__in=OPEN_STATUSES).count(),
            "in_progress": qs.filter(status="in_progress").count(),
            "pending": qs.filter(status="pending").count(),
            "resolved_total": qs.filter(status__in=["resolved", "closed"]).count(),
            "max": obj.max_open_tickets,
        }

    def validate_user_id(self, value):
        if self.instance and value != self.instance.user:
            raise serializers.ValidationError("Le profil est lié à un utilisateur fixe.")
        if not self.instance and AgentProfile.objects.filter(user=value).exists():
            raise serializers.ValidationError("Cet utilisateur a déjà un profil agent.")
        return value

    def create(self, validated):
        user = validated.get("user")
        if user.role == "requester":
            user.role = "agent_l1"
            user.save(update_fields=["role"])
        return super().create(validated)
