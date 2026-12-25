import os
import uuid

from django.conf import settings
from django.http import FileResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Team, User
from apps.assets.models import Asset
from apps.audit import services as audit
from apps.core.permissions import RBACPermission, user_has_perm
from apps.core.utils import client_ip
from apps.sla import services as sla
from apps.tickets import services
from apps.tickets.filters import TicketFilter
from apps.tickets.models import (
    Category,
    Ticket,
    TicketAttachment,
    TicketComment,
    TicketRelation,
)
from apps.tickets.serializers import (
    AttachmentSerializer,
    CSATSerializer,
    CategorySerializer,
    CommentSerializer,
    HistorySerializer,
    RelationSerializer,
    TicketCreateSerializer,
    TicketDetailSerializer,
    TicketListSerializer,
)


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "create": "category.manage",
        "update": "category.manage",
        "partial_update": "category.manage",
        "destroy": "category.manage",
    }
    queryset = Category.objects.select_related("parent", "default_team").all()
    filterset_fields = ["parent"]
    search_fields = ["name"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list" and self.request.query_params.get("root") == "1":
            qs = qs.filter(parent__isnull=True)
        return qs

    def perform_create(self, serializer):
        cat = serializer.save()
        audit.log(self.request.user, "category.created", "category", cat.pk, {"name": cat.name}, client_ip(self.request))

    def perform_destroy(self, instance):
        if instance.tickets.exists() or Category.objects.filter(parent=instance).exists():
            raise ValidationError("Impossible de supprimer une catégorie utilisée (tickets ou sous-catégories).")
        instance.delete()


class TicketViewSet(viewsets.ModelViewSet):
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["ticket.view_all", "ticket.view_own"],
        "retrieve": ["ticket.view_all", "ticket.view_own"],
        "create": "ticket.create",
        "update": "ticket.edit",
        "partial_update": "ticket.edit",
        "destroy": ["ticket.delete"],
        "transition": ["ticket.transition", "ticket.reopen"],
        "assign": "ticket.assign",
        "auto_assign": "ticket.assign",
        "merge": "ticket.merge",
        "relations": ["ticket.edit", "ticket.comment"],
        "reopen": ["ticket.reopen", "ticket.transition"],
        "rate": "ticket.rate",
        "comments": "ticket.comment",
        "attachments": "ticket.attach",
        "ai_insights": ["ticket.view_all", "ticket.view_own"],
        "delete_attachment": "ticket.attach",
    }
    filterset_class = TicketFilter
    search_fields = ["number", "title", "description", "requester__email", "requester__first_name", "requester__last_name"]
    ordering_fields = ["created_at", "updated_at", "priority", "status", "resolution_due_at", "number"]

    def get_queryset(self):
        qs = Ticket.objects.select_related(
            "requester", "assignee", "team", "category", "category__parent", "subcategory", "merged_into", "sla_policy", "csat"
        ).prefetch_related("assets")
        user = self.request.user
        if not user_has_perm(user, "ticket.view_all"):
            qs = qs.filter(requester=user)
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return TicketListSerializer
        if self.action == "create":
            return TicketCreateSerializer
        if self.action in ("update", "partial_update"):
            return TicketDetailSerializer
        return TicketDetailSerializer

    def _detail_response(self, ticket, status_code=status.HTTP_200_OK):
        return Response(TicketDetailSerializer(ticket, context={"request": self.request}).data, status=status_code)

    def create(self, request, *args, **kwargs):
        serializer = TicketCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user
        can_manage = user_has_perm(user, "ticket.view_all")

        requester = user
        requester_id = data.get("requester_id")
        if requester_id and can_manage:
            requester = User.objects.filter(pk=requester_id, is_active=True).first()
            if not requester:
                raise ValidationError({"requester_id": "Demandeur introuvable."})
        elif not can_manage:
            # un demandeur ne peut créer que pour lui-même ; un agent peut créer pour un demandeur
            requester = user

        priority = data.get("priority")
        if not priority:
            priority = services.priority_from_urgency_impact(data.get("urgency", "normal"), data.get("impact", "normal"))

        assignee = data.get("assignee") if can_manage else None
        team = data.get("team") if can_manage else None
        if assignee and not team:
            membership = assignee.team_memberships.select_related("team").first()
            if membership:
                team = membership.team

        ticket = services.create_ticket(
            requester=requester,
            title=data["title"],
            description=data["description"],
            type=data.get("type", "incident"),
            category=data.get("category"),
            subcategory=data.get("subcategory"),
            priority=priority,
            urgency=data.get("urgency", "normal"),
            impact=data.get("impact", "normal"),
            team=team,
            assignee=assignee,
            source="agent" if can_manage else "portal",
            assets=data.get("assets") or [],
            tags=data.get("tags") or [],
            auto_assign_flag=bool(data.get("auto_assign")) and can_manage,
            actor=user,
        )
        audit.log(user, "ticket.created", "ticket", ticket.number, {"title": ticket.title}, client_ip(request))
        ticket = self.get_queryset().get(pk=ticket.pk)
        return self._detail_response(ticket, status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", True)
        ticket = self.get_object()
        user = request.user
        if not user_has_perm(user, "ticket.edit"):
            raise PermissionDenied()
        editable = ["title", "description", "type", "priority", "urgency", "impact", "category", "subcategory", "tags", "assets"]
        changed = {}
        for field in editable:
            if field not in request.data:
                continue
            new_val = request.data.get(field)
            if field == "category":
                new_val = Category.objects.filter(pk=new_val).first() if new_val else None
            elif field == "subcategory":
                new_val = Category.objects.filter(pk=new_val).first() if new_val else None
            elif field == "assets":
                ids = new_val or []
                ticket.assets.set(Asset.objects.filter(pk__in=ids))
                continue
            if field == "tags":
                if not isinstance(new_val, list):
                    raise ValidationError({"tags": "Liste attendue."})
            if field == "type" and new_val not in dict(Ticket.TYPE_CHOICES):
                raise ValidationError({"type": "Type invalide."})
            if field == "priority" and new_val not in dict(Ticket.PRIORITY_CHOICES):
                raise ValidationError({"priority": "Priorité invalide."})
            if field in ("urgency", "impact") and new_val not in dict(Ticket.LEVEL_CHOICES):
                raise ValidationError({field: "Valeur invalide."})
            if field == "title" and (not str(new_val or "").strip() or len(str(new_val).strip()) < 3):
                raise ValidationError({"title": "Le titre doit contenir au moins 3 caractères."})
            old = getattr(ticket, field)
            if field in ("category", "subcategory"):
                old_repr = str(old) if old else ""
                setattr(ticket, field, new_val)
                if str(new_val) != old_repr:
                    changed[field] = (old_repr, str(new_val) if new_val else "")
            else:
                if old != new_val:
                    setattr(ticket, field, new_val.strip() if isinstance(new_val, str) else new_val)
                    changed[field] = (old, new_val)
        if not changed:
            return self._detail_response(ticket)
        ticket.save()
        for field, (old, new) in changed.items():
            services.add_history(ticket, user, "updated", field, old, new)
        if ("priority" in changed or "category" in changed or "type" in changed) and ticket.sla_policy_id:
            # recalcul du SLA avec la nouvelle politique à partir de maintenant
            now = timezone.now()
            if ticket.sla_paused_at:
                sla.resume_sla(ticket, now)
            policy = sla.select_policy(ticket.priority, ticket.category)
            if policy:
                ticket.sla_policy = policy
                cal = policy.calendar or sla.default_calendar()
                if not ticket.first_response_at:
                    ticket.response_due_at = sla.add_business_seconds(now, policy.response_minutes * 60, cal)
                    ticket.response_breached = False
                if not ticket.resolved_at:
                    ticket.resolution_due_at = sla.add_business_seconds(now, policy.resolution_minutes * 60, cal)
                    ticket.resolution_breached = False
                    ticket.sla_alerted = False
                ticket.save()
                services.add_history(ticket, user, "sla_recalculated", "sla_policy", "", policy.name)
        audit.log(user, "ticket.updated", "ticket", ticket.number, {"fields": list(changed.keys())}, client_ip(request))
        return self._detail_response(ticket)

    def partial_update(self, request, *args, **kwargs):
        return self.update(request, *args, **kwargs)

    def perform_destroy(self, instance):
        user = self.request.user
        audit.log(user, "ticket.deleted", "ticket", instance.number, {"title": instance.title}, client_ip(self.request))
        instance.delete()

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        ticket = self.get_object()
        new_status = request.data.get("status")
        note = request.data.get("note", "")
        is_reopen = ticket.status in services.REOPEN_STATUSES and new_status == "open"
        if is_reopen and not user_has_perm(request.user, "ticket.transition"):
            if ticket.requester != request.user:
                raise PermissionDenied()
        ticket = services.transition(ticket, new_status, request.user, note=note)
        audit.log(request.user, "ticket.transition", "ticket", ticket.number, {"to": new_status}, client_ip(request))
        return self._detail_response(ticket)

    @action(detail=True, methods=["post"], url_path="assign")
    def assign(self, request, pk=None):
        ticket = self.get_object()
        assignee = None
        if request.data.get("assignee_id") not in (None, ""):
            assignee = User.objects.filter(pk=request.data.get("assignee_id"), is_active=True).first()
            if not assignee:
                raise ValidationError({"assignee_id": "Agent introuvable."})
        team = None
        if "team_id" in request.data:
            team_id = request.data.get("team_id")
            if team_id not in (None, ""):
                team = Team.objects.filter(pk=team_id, is_active=True).first()
                if not team:
                    raise ValidationError({"team_id": "Équipe introuvable."})
            else:
                # Retirer explicitement l'équipe uniquement si l'agent n'en impose pas une
                if assignee is None:
                    ticket.team = None
                    ticket.save(update_fields=["team", "updated_at"])
        ticket = services.assign(ticket, assignee=assignee if "assignee_id" in request.data else ticket.assignee,
                                 team=team if team is not None else (None if "team_id" not in request.data or request.data.get("team_id") in (None, "") else ticket.team),
                                 actor=request.user)
        return self._detail_response(self.get_queryset().get(pk=ticket.pk))

    @action(detail=True, methods=["post"], url_path="auto-assign")
    def auto_assign(self, request, pk=None):
        ticket = self.get_object()
        changed = services.auto_assign(ticket, request.user)
        fresh = self.get_queryset().get(pk=ticket.pk)
        return Response({"assigned": changed, "ticket": TicketDetailSerializer(fresh, context={"request": request}).data})

    @action(detail=True, methods=["post"])
    def merge(self, request, pk=None):
        source = self.get_object()
        target_id = request.data.get("target_id")
        target = Ticket.objects.filter(pk=target_id).first()
        if not target:
            raise ValidationError({"target_id": "Ticket cible introuvable."})
        services.merge_tickets(source, target, request.user)
        return self._detail_response(self.get_queryset().get(pk=target.pk))

    @action(detail=True, methods=["post"])
    def relations(self, request, pk=None):
        ticket = self.get_object()
        to_id = request.data.get("to_ticket_id")
        relation_type = request.data.get("relation_type", "related")
        to_ticket = Ticket.objects.filter(pk=to_id).first()
        if not to_ticket:
            raise ValidationError({"to_ticket_id": "Ticket introuvable."})
        services.add_relation(ticket, to_ticket, relation_type, request.user)
        return self._detail_response(self.get_queryset().get(pk=ticket.pk))

    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        ticket = self.get_object()
        if ticket.status not in services.REOPEN_STATUSES:
            raise ValidationError({"detail": "Seul un ticket résolu ou fermé peut être réouvert."})
        ticket = services.transition(ticket, "open", request.user)
        return self._detail_response(ticket)

    @action(detail=True, methods=["post"])
    def rate(self, request, pk=None):
        ticket = self.get_object()
        csat = services.rate_ticket(ticket, request.user, request.data.get("score"), request.data.get("comment", ""))
        audit.log(request.user, "ticket.rated", "ticket", ticket.number, {"score": csat.score}, client_ip(request))
        return Response(CSATSerializer(csat).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"])
    def comments(self, request, pk=None):
        ticket = self.get_object()
        if request.method == "GET":
            qs = ticket.comments.select_related("author").prefetch_related("attachments")
            if not user_has_perm(request.user, "ticket.view_all"):
                qs = qs.filter(is_internal=False)
            return Response(CommentSerializer(qs, many=True).data)
        if not user_has_perm(request.user, "ticket.comment"):
            raise PermissionDenied()
        is_internal = bool(request.data.get("is_internal", False))
        comment = services.add_comment(ticket, request.user, request.data.get("body", ""), is_internal=is_internal)
        # pièces jointes éventuelles liées au commentaire
        files = request.FILES.getlist("files") or request.FILES.getlist("file")
        for f in files:
            self._store_attachment(ticket, request.user, f, comment=comment)
        audit.log(request.user, "ticket.commented", "ticket", ticket.number, {"internal": is_internal}, client_ip(request))
        return Response(CommentSerializer(comment).data, status=status.HTTP_201_CREATED)

    def _validate_upload(self, f):
        ext = os.path.splitext(f.name)[1].lower().lstrip(".")
        if ext not in settings.ATTACHMENT_ALLOWED_EXTENSIONS:
            raise ValidationError({"file": f"Type de fichier non autorisé (.{ext}). Extensions permises : {', '.join(settings.ATTACHMENT_ALLOWED_EXTENSIONS)}."})
        if f.size > settings.ATTACHMENT_MAX_BYTES:
            raise ValidationError({"file": "Fichier trop volumineux (max 10 Mo)."})
        return ext

    def _store_attachment(self, ticket, user, f, comment=None):
        ext = self._validate_upload(f)
        safe_name = os.path.basename(f.name)[:200]
        f.name = f"{uuid.uuid4().hex}.{ext}"
        attachment = TicketAttachment.objects.create(
            ticket=ticket, comment=comment, uploaded_by=user, file=f,
            filename=safe_name, content_type=getattr(f, "content_type", "") or "", size=f.size,
        )
        services.add_history(ticket, user, "attachment_added", "attachment", "", safe_name)
        return attachment

    @action(detail=True, methods=["post"], url_path="attachments", parser_classes=[MultiPartParser, FormParser])
    def attachments(self, request, pk=None):
        ticket = self.get_object()
        if not user_has_perm(request.user, "ticket.attach"):
            raise PermissionDenied()
        files = request.FILES.getlist("files") or request.FILES.getlist("file")
        if not files:
            raise ValidationError({"file": "Aucun fichier fourni."})
        comment = None
        if request.data.get("comment_id"):
            comment = TicketComment.objects.filter(pk=request.data.get("comment_id"), ticket=ticket).first()
        created = [self._store_attachment(ticket, request.user, f, comment=comment) for f in files]
        return Response(AttachmentSerializer(created, many=True, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["delete"], url_path=r"attachments/(?P<attachment_id>[0-9]+)")
    def delete_attachment(self, request, pk=None, attachment_id=None):
        ticket = self.get_object()
        att = TicketAttachment.objects.filter(pk=attachment_id, ticket=ticket).first()
        if not att:
            raise ValidationError({"detail": "Pièce jointe introuvable."})
        if att.uploaded_by != request.user and not user_has_perm(request.user, "ticket.delete"):
            raise PermissionDenied()
        services.add_history(ticket, request.user, "attachment_removed", "attachment", att.filename, "")
        att.file.delete(save=False)
        att.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"], url_path="ai-insights")
    def ai_insights(self, request, pk=None):
        from apps.ai import services as ai

        ticket = self.get_object()
        return Response(ai.ticket_insights(ticket, user=request.user))


class AttachmentDownloadView(APIView):
    permission_classes = [RBACPermission]

    def get(self, request, pk):
        att = TicketAttachment.objects.select_related("ticket", "comment", "uploaded_by").filter(pk=pk).first()
        if not att:
            return Response({"detail": "Introuvable."}, status=404)
        user = request.user
        if not user_has_perm(user, "ticket.view_all"):
            if att.ticket.requester_id != user.pk:
                raise PermissionDenied()
            if att.comment and att.comment.is_internal:
                raise PermissionDenied()
        audit.log(user, "attachment.downloaded", "ticket", att.ticket.number, {"file": att.filename}, client_ip(request))
        try:
            return FileResponse(att.file.open("rb"), as_attachment=True, filename=att.filename,
                                content_type=att.content_type or "application/octet-stream")
        except FileNotFoundError:
            return Response({"detail": "Fichier absent du stockage."}, status=404)
