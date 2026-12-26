from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import (
    AgentProfile,
    Department,
    Skill,
    Team,
    TeamMembership,
    User,
)
from apps.accounts.serializers import (
    AgentProfileSerializer,
    DepartmentSerializer,
    SkillSerializer,
    TeamSerializer,
    UserLightSerializer,
    UserSerializer,
    UserWriteSerializer,
)
from apps.audit import services as audit
from apps.core.permissions import RBACPermission, user_has_perm
from apps.core.utils import client_ip


class UserViewSet(viewsets.ModelViewSet):
    permission_classes = [RBACPermission]
    # Annuaire : tout utilisateur authentifié peut lister/consulter (fiche allégée pour un demandeur).
    perm_map = {
        "create": "user.manage",
        "update": "user.manage",
        "partial_update": "user.manage",
        "destroy": "user.manage",
        "agents": ["ticket.view_all", "agent.manage", "user.manage"],
        "requesters": ["ticket.view_all", "user.manage", "team.manage"],
    }
    queryset = User.objects.select_related("department", "agent_profile").prefetch_related("skills", "team_memberships")
    search_fields = ["email", "first_name", "last_name", "job_title"]
    filterset_fields = ["role", "department", "is_active"]
    ordering_fields = ["email", "date_joined", "first_name"]

    def _can_see_full_directory(self):
        user = self.request.user
        return any(
            user_has_perm(user, code)
            for code in ("user.manage", "ticket.view_all", "agent.manage", "team.manage")
        )

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action in ("list", "retrieve") and not self._can_see_full_directory():
            qs = qs.filter(is_active=True)
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return UserWriteSerializer
        if self.action in ("list", "retrieve") and not self._can_see_full_directory():
            return UserLightSerializer
        return UserSerializer

    def perform_create(self, serializer):
        user = serializer.save()
        audit.log(self.request.user, "user.created", "user", user.pk, {"email": user.email, "role": user.role}, client_ip(self.request))

    def perform_update(self, serializer):
        user = serializer.save()
        audit.log(self.request.user, "user.updated", "user", user.pk, {"email": user.email, "role": user.role}, client_ip(self.request))

    def perform_destroy(self, instance):
        if instance == self.request.user:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Vous ne pouvez pas désactiver votre propre compte.")
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        audit.log(self.request.user, "user.deactivated", "user", instance.pk, {}, client_ip(self.request))

    @action(detail=False, methods=["get"])
    def agents(self, request):
        qs = self.get_queryset().exclude(role="requester").filter(is_active=True)
        return Response(UserSerializer(qs, many=True).data)

    @action(detail=False, methods=["get"])
    def requesters(self, request):
        qs = self.get_queryset().filter(is_active=True)
        return Response(UserSerializer(qs, many=True).data)


class TeamViewSet(viewsets.ModelViewSet):
    serializer_class = TeamSerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["ticket.view_all", "kb.view"],
        "retrieve": ["ticket.view_all", "kb.view"],
        "create": "team.manage",
        "update": "team.manage",
        "partial_update": "team.manage",
        "destroy": "team.manage",
        "add_member": "team.manage",
        "remove_member": "team.manage",
    }
    queryset = Team.objects.prefetch_related("memberships__user").annotate(
        open_tickets_count=Count(
            "tickets", filter=Q(tickets__status__in=["new", "qualification", "open", "assigned", "in_progress", "pending"]), distinct=True
        )
    )
    search_fields = ["name", "description"]

    def perform_create(self, serializer):
        team = serializer.save()
        audit.log(self.request.user, "team.created", "team", team.pk, {"name": team.name}, client_ip(self.request))

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        audit.log(self.request.user, "team.deactivated", "team", instance.pk, {}, client_ip(self.request))

    @action(detail=True, methods=["post"], url_path="members")
    def add_member(self, request, pk=None):
        team = self.get_object()
        user_id = request.data.get("user_id")
        is_lead = bool(request.data.get("is_lead", False))
        user = User.objects.filter(pk=user_id).first()
        if not user:
            return Response({"detail": "Utilisateur introuvable."}, status=status.HTTP_404_NOT_FOUND)
        membership, _ = TeamMembership.objects.get_or_create(team=team, user=user, defaults={"is_lead": is_lead})
        if is_lead and not membership.is_lead:
            membership.is_lead = True
            membership.save(update_fields=["is_lead"])
        audit.log(request.user, "team.member_added", "team", team.pk, {"user": user.email}, client_ip(request))
        return Response(TeamSerializer(self.get_queryset().get(pk=team.pk)).data)

    @action(detail=True, methods=["post"], url_path="members/(?P<user_id>[0-9]+)/remove")
    def remove_member(self, request, pk=None, user_id=None):
        team = self.get_object()
        TeamMembership.objects.filter(team=team, user_id=user_id).delete()
        audit.log(request.user, "team.member_removed", "team", team.pk, {"user_id": user_id}, client_ip(request))
        return Response(TeamSerializer(self.get_queryset().get(pk=team.pk)).data)


class AgentProfileViewSet(viewsets.ModelViewSet):
    serializer_class = AgentProfileSerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["ticket.view_all", "agent.manage"],
        "retrieve": ["ticket.view_all", "agent.manage"],
        "create": "agent.manage",
        "update": "agent.manage",
        "partial_update": "agent.manage",
        "destroy": "agent.manage",
    }
    queryset = (
        AgentProfile.objects.select_related("user")
        .prefetch_related("user__skills")
        .annotate(
            _open_count=Count(
                "user__assigned_tickets",
                filter=Q(user__assigned_tickets__status__in=["new", "qualification", "open", "assigned", "in_progress", "pending"]),
                distinct=True,
            ),
            _in_progress_count=Count(
                "user__assigned_tickets",
                filter=Q(user__assigned_tickets__status="in_progress"),
                distinct=True,
            ),
            _pending_count=Count(
                "user__assigned_tickets",
                filter=Q(user__assigned_tickets__status="pending"),
                distinct=True,
            ),
            _resolved_count=Count(
                "user__assigned_tickets",
                filter=Q(user__assigned_tickets__status__in=["resolved", "closed"]),
                distinct=True,
            ),
        )
        .order_by("user__email")
    )
    filterset_fields = ["level", "availability"]

    @action(detail=False, methods=["patch"], url_path="me")
    def update_me(self, request):
        profile, _ = AgentProfile.objects.get_or_create(user=request.user)
        availability = request.data.get("availability")
        if availability in dict(AgentProfile.AVAILABILITY_CHOICES):
            profile.availability = availability
            profile.save(update_fields=["availability"])
        return Response(AgentProfileSerializer(profile).data)

    def perform_create(self, serializer):
        profile = serializer.save()
        audit.log(self.request.user, "agent.created", "user", profile.user.pk, {"level": profile.level}, client_ip(self.request))


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["ticket.view_all", "kb.view"],
        "retrieve": ["ticket.view_all", "kb.view"],
        "create": "user.manage",
        "update": "user.manage",
        "partial_update": "user.manage",
        "destroy": "user.manage",
    }
    queryset = Department.objects.all()
    search_fields = ["name"]


class SkillViewSet(viewsets.ModelViewSet):
    serializer_class = SkillSerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["ticket.view_all", "agent.manage"],
        "retrieve": ["ticket.view_all", "agent.manage"],
        "create": "agent.manage",
        "update": "agent.manage",
        "partial_update": "agent.manage",
        "destroy": "agent.manage",
    }
    queryset = Skill.objects.all()
    search_fields = ["name"]
