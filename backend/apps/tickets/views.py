import base64
import hmac
import os
import re
import secrets
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db.models import Count, Prefetch
from django.http import FileResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Team, User
from apps.assets.models import Asset
from apps.audit import services as audit
from apps.catalog.services import validate_service_data
from apps.core.permissions import RBACPermission, user_has_perm
from apps.core.utils import client_ip
from apps.sla import services as sla
from apps.tickets import services
from apps.tickets.filters import TicketFilter
from apps.tickets import inbound_email
from apps.tickets import tasks as ticket_tasks
from apps.tickets.models import (
    Category,
    InboundEmail,
    InboundEmailConfig,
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
        "qualify": ["ticket.transition", "ticket.edit"],
        "escalate": "ticket.transition",
        "transfer": "ticket.assign",
        "approve": "service.approve",
        "reject": "service.approve",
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
        base = Ticket.objects.select_related(
            "requester", "requester__department", "assignee", "team", "category", "category__parent", "subcategory",
            "merged_into", "sla_policy", "sla_policy__calendar", "csat",
            "service", "approved_by",
        ).order_by("-created_at")
        if self.action == "list":
            qs = base.annotate(
                attachment_count=Count("attachments", distinct=True),
                comment_count=Count("comments", distinct=True),
            )
        else:
            qs = base.prefetch_related(
                "assets",
                "merged_tickets",
                Prefetch("comments", queryset=TicketComment.objects.select_related("author").prefetch_related("attachments__uploaded_by")),
                Prefetch("attachments", queryset=TicketAttachment.objects.select_related("uploaded_by", "comment")),
                Prefetch("outgoing_relations", queryset=TicketRelation.objects.select_related("from_ticket", "to_ticket")),
                Prefetch("incoming_relations", queryset=TicketRelation.objects.select_related("from_ticket", "to_ticket")),
                "history__actor",
            )
        user = self.request.user
        if not user_has_perm(user, "ticket.view_all"):
            qs = qs.filter(requester=user)
        return qs

    def _fetch_detail(self, pk):
        return self.get_queryset().get(pk=pk)

    def get_serializer_class(self):
        if self.action == "list":
            return TicketListSerializer
        if self.action == "create":
            return TicketCreateSerializer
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

        service = data.get("service")
        ticket_type = data.get("type", "incident")
        service_data = {}
        if service:
            if not service.is_active or (not service.is_public and not can_manage):
                raise ValidationError({"service": "Ce service n'est pas disponible."})
            service_data = validate_service_data(service, data.get("service_data") or {})
            ticket_type = "request"

        priority = data.get("priority")
        if not priority:
            if service:
                priority = service.default_priority
            else:
                priority = services.priority_from_urgency_impact(data.get("urgency", "normal"), data.get("impact", "normal"))

        category = data.get("category")
        if not category and service and service.default_category_id:
            category = service.default_category
        assignee = data.get("assignee") if can_manage else None
        team = data.get("team") if can_manage else None
        if not team and service and service.default_team_id:
            team = service.default_team
        if assignee and not team:
            membership = assignee.team_memberships.select_related("team").first()
            if membership:
                team = membership.team

        ticket = services.create_ticket(
            requester=requester,
            title=data["title"],
            description=data["description"],
            type=ticket_type,
            category=category,
            subcategory=data.get("subcategory"),
            priority=priority,
            urgency=data.get("urgency", "normal"),
            impact=data.get("impact", "normal"),
            criticality=data.get("criticality"),
            team=team,
            assignee=assignee,
            service=service,
            service_data=service_data,
            source="agent" if can_manage else "portal",
            assets=data.get("assets") or [],
            tags=data.get("tags") or [],
            auto_assign_flag=bool(data.get("auto_assign")) and can_manage,
            actor=user,
            ip=client_ip(request),
        )
        ticket = self._fetch_detail(ticket.pk)
        return self._detail_response(ticket, status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        ticket = self.get_object()
        user = request.user
        if not user_has_perm(user, "ticket.edit"):
            raise PermissionDenied()
        data = request.data
        changed = {}

        # --- Catégorie / sous-catégorie : cohérence parent/enfant ---
        new_category = ticket.category
        if "category" in data:
            raw = data.get("category")
            if raw in (None, ""):
                new_category = None
            else:
                try:
                    new_category = Category.objects.filter(pk=raw).first()
                except (ValueError, TypeError):
                    new_category = None
                if not new_category:
                    raise ValidationError({"category": "Catégorie introuvable."})
        new_subcategory = ticket.subcategory
        if "subcategory" in data:
            raw = data.get("subcategory")
            if raw in (None, ""):
                new_subcategory = None
            else:
                try:
                    new_subcategory = Category.objects.filter(pk=raw).first()
                except (ValueError, TypeError):
                    new_subcategory = None
                if not new_subcategory:
                    raise ValidationError({"subcategory": "Sous-catégorie introuvable."})
        if "subcategory" not in data and "category" in data and new_subcategory:
            # La catégorie change sans préciser de sous-catégorie : on détache l'ancienne si incohérente
            if new_subcategory.parent_id != getattr(new_category, "pk", None):
                new_subcategory = None
        if new_subcategory:
            if new_subcategory.parent_id is None:
                raise ValidationError({"subcategory": "La sous-catégorie doit appartenir à une catégorie parente."})
            if new_category is None:
                new_category = new_subcategory.parent
            elif new_subcategory.parent_id != new_category.pk:
                raise ValidationError({"subcategory": "La sous-catégorie n'appartient pas à la catégorie choisie."})
        if new_category != ticket.category:
            changed["category"] = (
                str(ticket.category) if ticket.category else "",
                str(new_category) if new_category else "",
            )
            ticket.category = new_category
        if new_subcategory != ticket.subcategory:
            changed["subcategory"] = (
                str(ticket.subcategory) if ticket.subcategory else "",
                str(new_subcategory) if new_subcategory else "",
            )
            ticket.subcategory = new_subcategory

        choices_map = {
            "type": Ticket.TYPE_CHOICES,
            "priority": Ticket.PRIORITY_CHOICES,
            "urgency": Ticket.LEVEL_CHOICES,
            "impact": Ticket.LEVEL_CHOICES,
            "criticality": Ticket.CRITICALITY_CHOICES,
        }
        old_priority = ticket.priority
        for field in ("title", "description", "type", "priority", "urgency", "impact", "criticality"):
            if field not in data:
                continue
            value = data.get(field)
            if isinstance(value, str):
                value = value.strip()
            if field in choices_map and value not in dict(choices_map[field]):
                raise ValidationError({field: "Valeur invalide."})
            if field == "title" and len(value or "") < 3:
                raise ValidationError({"title": "Le titre doit contenir au moins 3 caractères."})
            if field == "description" and len(value or "") < 5:
                raise ValidationError({"description": "La description doit contenir au moins 5 caractères."})
            old = getattr(ticket, field)
            if old != value:
                setattr(ticket, field, value)
                changed[field] = (old, value)

        if "tags" in data:
            new_tags = services.normalize_tags(data.get("tags"))
            if ticket.tags != new_tags:
                changed["tags"] = (ticket.tags, new_tags)
                ticket.tags = new_tags

        if "assets" in data:
            raw_assets = data.get("assets") or []
            if not isinstance(raw_assets, (list, tuple)):
                raise ValidationError({"assets": "Liste d'identifiants attendue."})
            try:
                asset_ids = {int(a) for a in raw_assets}
            except (TypeError, ValueError):
                raise ValidationError({"assets": "Identifiants d'actifs invalides."})
            found = set(Asset.objects.filter(pk__in=asset_ids).values_list("pk", flat=True))
            missing = asset_ids - found
            if missing:
                raise ValidationError({"assets": f"Actif(s) introuvable(s) : {', '.join(str(m) for m in sorted(missing))}."})
            current_ids = set(ticket.assets.values_list("pk", flat=True))
            if current_ids != found:
                ticket.assets.set(found)
                changed["assets"] = (sorted(current_ids), sorted(found))

        if "is_major" in data and bool(data.get("is_major")) != ticket.is_major:
            if bool(data.get("is_major")):
                services.escalate_ticket(ticket, user, "Incident majeur déclaré", ip=client_ip(request))
                changed["is_major"] = (False, True)
            else:
                ticket.is_major = False
                changed["is_major"] = (True, False)
        if not changed:
            return self._detail_response(ticket)
        ticket.save()
        for field, (old, new) in changed.items():
            services.add_history(ticket, user, "updated", field, old, new)
        if "priority" in changed and ticket.priority == "critical":
            services.maybe_escalate_on_update(ticket, user, old_priority=old_priority, ip=client_ip(request))
        if (
            any(k in changed for k in ("priority", "category", "type"))
            and ticket.sla_policy_id
            and ticket.status in services.OPEN_STATUSES
        ):
            # Recalcul du SLA avec la nouvelle politique à partir de maintenant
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
                ticket.resolution_due_at = sla.add_business_seconds(now, policy.resolution_minutes * 60, cal)
                ticket.resolution_breached = False
                ticket.sla_alerted = False
                ticket.save()
                services.add_history(ticket, user, "sla_recalculated", "sla_policy", "", policy.name)
        audit.log(user, "ticket.updated", "ticket", ticket.number, {"fields": list(changed.keys())}, client_ip(request))
        return self._detail_response(self._fetch_detail(ticket.pk))

    def partial_update(self, request, *args, **kwargs):
        return self.update(request, *args, **kwargs)

    def perform_destroy(self, instance):
        user = self.request.user
        audit.log(user, "ticket.deleted", "ticket", instance.number, {"title": instance.title}, client_ip(self.request))
        instance.delete()

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        ticket = self.get_object()
        ticket = services.approve_service_request(
            ticket, request.user, note=request.data.get("note", ""), ip=client_ip(request)
        )
        return self._detail_response(self._fetch_detail(ticket.pk))

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        ticket = self.get_object()
        ticket = services.reject_service_request(
            ticket, request.user, note=request.data.get("note", ""), ip=client_ip(request)
        )
        return self._detail_response(self._fetch_detail(ticket.pk))

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        ticket = self.get_object()
        new_status = request.data.get("status")
        note = request.data.get("note", "")
        is_reopen = ticket.status in services.REOPEN_STATUSES and new_status == "open"
        if not user_has_perm(request.user, "ticket.transition"):
            if not (is_reopen and ticket.requester == request.user):
                raise PermissionDenied()
        ticket = services.transition(ticket, new_status, request.user, note=note, ip=client_ip(request))
        return self._detail_response(self._fetch_detail(ticket.pk))

    @action(detail=True, methods=["post"])
    def qualify(self, request, pk=None):
        """Qualifie le ticket : passe en statut Qualification et applique les champs fournis."""
        ticket = self.get_object()
        user = request.user
        data = request.data or {}
        if ticket.status == "new":
            ticket = services.transition(ticket, "qualification", user, note=data.get("note", ""), ip=client_ip(request))
        elif ticket.status != "qualification":
            raise ValidationError({"status": "La qualification n'est possible que depuis le statut Nouveau."})

        changed = []
        category = ticket.category
        subcategory = ticket.subcategory
        if "category" in data:
            raw = data.get("category")
            category = None
            if raw not in (None, ""):
                try:
                    category = Category.objects.filter(pk=int(raw)).first()
                except (TypeError, ValueError):
                    category = None
                if not category:
                    raise ValidationError({"category": "Catégorie introuvable."})
        if "subcategory" in data:
            raw = data.get("subcategory")
            subcategory = None
            if raw not in (None, ""):
                try:
                    subcategory = Category.objects.filter(pk=int(raw)).first()
                except (TypeError, ValueError):
                    subcategory = None
                if not subcategory:
                    raise ValidationError({"subcategory": "Sous-catégorie introuvable."})
        if subcategory:
            if subcategory.parent_id is None:
                raise ValidationError({"subcategory": "La sous-catégorie doit appartenir à une catégorie parente."})
            if category and subcategory.parent_id != category.pk:
                raise ValidationError({"subcategory": "La sous-catégorie n'appartient pas à la catégorie choisie."})
            if not category:
                category = subcategory.parent
        if category != ticket.category:
            changed.append(("category", str(ticket.category) if ticket.category else "", str(category) if category else ""))
            ticket.category = category
        if subcategory != ticket.subcategory:
            changed.append(("subcategory", str(ticket.subcategory) if ticket.subcategory else "", str(subcategory) if subcategory else ""))
            ticket.subcategory = subcategory
        for field, choices in (
            ("priority", Ticket.PRIORITY_CHOICES),
            ("urgency", Ticket.LEVEL_CHOICES),
            ("impact", Ticket.LEVEL_CHOICES),
            ("criticality", Ticket.CRITICALITY_CHOICES),
        ):
            if field in data:
                value = str(data.get(field) or "").strip()
                if value not in dict(choices):
                    raise ValidationError({field: "Valeur invalide."})
                old = getattr(ticket, field)
                if old != value:
                    setattr(ticket, field, value)
                    changed.append((field, old, value))
        team = ticket.team
        if "team_id" in data:
            raw = data.get("team_id")
            if raw in (None, ""):
                team = None
            else:
                team = Team.objects.filter(pk=raw, is_active=True).first()
                if not team:
                    raise ValidationError({"team_id": "Équipe introuvable."})
            if team != ticket.team:
                changed.append(("team", ticket.team.name if ticket.team else "", team.name if team else ""))
                ticket.team = team
        assignee = ticket.assignee
        if "assignee_id" in data:
            raw = data.get("assignee_id")
            if raw in (None, ""):
                assignee = None
            else:
                assignee = User.objects.filter(pk=raw, is_active=True).first()
                if not assignee:
                    raise ValidationError({"assignee_id": "Agent introuvable."})
                if assignee.role in ("requester", "auditor"):
                    raise ValidationError({"assignee_id": "Cet utilisateur ne peut pas être affecté à un ticket."})
            if assignee != ticket.assignee:
                old_status = ticket.status
                changed.append(("assignee", ticket.assignee.email if ticket.assignee else "", assignee.email if assignee else ""))
                ticket.assignee = assignee
                if assignee and ticket.status == "qualification":
                    ticket.status = "assigned"
                    changed.append(("status", old_status, "assigned"))
        ticket.save()
        for field, old, new in changed:
            services.add_history(ticket, user, "qualified" if field == "category" else "updated", field, old, new)
        if not changed:
            services.add_history(ticket, user, "qualified", "status", "", "qualification")
        if ticket.assignee and ticket.assignee != user:
            from apps.notifications.services import notify

            notify(ticket.assignee, "Ticket affecté", f"Le ticket {ticket.number} — {ticket.title} vous a été affecté.", kind="assignment", link=f"/tickets/{ticket.id}")
        audit.log(user, "ticket.qualified", "ticket", ticket.number, {"fields": [c[0] for c in changed]}, client_ip(request))
        return self._detail_response(self._fetch_detail(ticket.pk))

    @action(detail=True, methods=["post"])
    def escalate(self, request, pk=None):
        ticket = self.get_object()
        reason = (request.data.get("reason") or "Escalade manuelle").strip()[:240]
        services.escalate_ticket(ticket, request.user, reason, ip=client_ip(request))
        return self._detail_response(self._fetch_detail(ticket.pk))

    @action(detail=True, methods=["post"])
    def transfer(self, request, pk=None):
        ticket = self.get_object()
        raw = request.data.get("assignee_id")
        if raw in (None, ""):
            raise ValidationError({"assignee_id": "Sélectionnez le technicien cible."})
        assignee = User.objects.filter(pk=raw, is_active=True).first()
        if not assignee:
            raise ValidationError({"assignee_id": "Agent introuvable."})
        ticket = services.transfer_ticket(
            ticket, assignee, request.user, note=(request.data.get("note") or "").strip(), ip=client_ip(request)
        )
        return self._detail_response(self._fetch_detail(ticket.pk))

    @action(detail=True, methods=["post"], url_path="assign")
    def assign(self, request, pk=None):
        ticket = self.get_object()
        data = request.data
        kwargs = {"actor": request.user, "ip": client_ip(request)}

        if "assignee_id" in data:
            raw = data.get("assignee_id")
            if raw in (None, ""):
                kwargs["assignee"] = None
            else:
                assignee = User.objects.filter(pk=raw, is_active=True).first()
                if not assignee:
                    raise ValidationError({"assignee_id": "Agent introuvable."})
                if assignee.role in ("requester", "auditor"):
                    raise ValidationError({"assignee_id": "Cet utilisateur ne peut pas être affecté à un ticket."})
                kwargs["assignee"] = assignee
        if "team_id" in data:
            raw = data.get("team_id")
            if raw in (None, ""):
                kwargs["team"] = None
            else:
                team = Team.objects.filter(pk=raw, is_active=True).first()
                if not team:
                    raise ValidationError({"team_id": "Équipe introuvable."})
                kwargs["team"] = team

        ticket = services.assign(ticket, **kwargs)
        return self._detail_response(self._fetch_detail(ticket.pk))

    @action(detail=True, methods=["post"], url_path="auto-assign")
    def auto_assign(self, request, pk=None):
        ticket = self.get_object()
        changed = services.auto_assign(ticket, request.user)
        fresh = self._fetch_detail(ticket.pk)
        return Response({"assigned": changed, "ticket": TicketDetailSerializer(fresh, context={"request": request}).data})

    @action(detail=True, methods=["post"])
    def merge(self, request, pk=None):
        source = self.get_object()
        target_id = request.data.get("target_id")
        try:
            target = Ticket.objects.filter(pk=target_id).first()
        except (ValueError, TypeError):
            target = None
        if not target:
            raise ValidationError({"target_id": "Ticket cible introuvable."})
        services.merge_tickets(source, target, request.user, ip=client_ip(request))
        return self._detail_response(self._fetch_detail(target.pk))

    @action(detail=True, methods=["post"])
    def relations(self, request, pk=None):
        ticket = self.get_object()
        to_id = request.data.get("to_ticket_id")
        relation_type = request.data.get("relation_type", "related")
        try:
            to_ticket = Ticket.objects.filter(pk=to_id).first()
        except (ValueError, TypeError):
            to_ticket = None
        if not to_ticket:
            raise ValidationError({"to_ticket_id": "Ticket introuvable."})
        services.add_relation(ticket, to_ticket, relation_type, request.user)
        return self._detail_response(self._fetch_detail(ticket.pk))

    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        ticket = self.get_object()
        if ticket.status not in services.REOPEN_STATUSES:
            raise ValidationError({"detail": "Seul un ticket résolu ou fermé peut être réouvert."})
        ticket = services.transition(ticket, "open", request.user, ip=client_ip(request))
        return self._detail_response(self._fetch_detail(ticket.pk))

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

    # Signatures binaires minimales : empêche de renommer un exécutable en image/PDF.
    _MAGIC = {
        "png": (b"\x89PNG\r\n\x1a\n",),
        "jpg": (b"\xff\xd8\xff",),
        "jpeg": (b"\xff\xd8\xff",),
        "gif": (b"GIF87a", b"GIF89a"),
        "pdf": (b"%PDF-",),
        "zip": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
        "docx": (b"PK\x03\x04",),
        "xlsx": (b"PK\x03\x04",),
        "doc": (b"\xd0\xcf\x11\xe0",),
        "xls": (b"\xd0\xcf\x11\xe0",),
    }

    def _check_signature(self, f, ext):
        if ext == "webp":
            head = f.read(12)
            f.seek(0)
            if len(head) < 12 or head[:4] != b"RIFF" or head[8:12] != b"WEBP":
                raise ValidationError({"file": "Le contenu du fichier ne correspond pas à son extension (.webp)."})
            return
        if ext == "mp4":
            head = f.read(12)
            f.seek(0)
            if len(head) < 8 or head[4:8] != b"ftyp":
                raise ValidationError({"file": "Le contenu du fichier ne correspond pas à son extension (.mp4)."})
            return
        expected = self._MAGIC.get(ext)
        if not expected:
            return
        head = f.read(max(len(sig) for sig in expected))
        f.seek(0)
        if not any(head.startswith(sig) for sig in expected):
            raise ValidationError({"file": "Le contenu du fichier ne correspond pas à son extension."})

    def _validate_upload(self, f):
        name = getattr(f, "name", "") or ""
        ext = os.path.splitext(name)[1].lower().lstrip(".")
        if not ext or ext not in settings.ATTACHMENT_ALLOWED_EXTENSIONS:
            raise ValidationError({"file": f"Type de fichier non autorisé (.{ext or '?'}). Extensions permises : {', '.join(settings.ATTACHMENT_ALLOWED_EXTENSIONS)}."})
        if f.size > settings.ATTACHMENT_MAX_BYTES:
            raise ValidationError({"file": "Fichier trop volumineux (max 10 Mo)."})
        if f.size == 0:
            raise ValidationError({"file": "Le fichier est vide."})
        self._check_signature(f, ext)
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


# ---------------------------------------------------------------------------
# Email entrant : configuration, journal, webhook et test IMAP
# ---------------------------------------------------------------------------

def _inbound_config_payload(config):
    return {
        "address": config.address,
        "imap_host": config.imap_host,
        "imap_port": config.imap_port,
        "imap_user": config.imap_user,
        "imap_password_set": bool(config.imap_password),
        "imap_ssl": config.imap_ssl,
        "imap_folder": config.imap_folder,
        "polling_enabled": config.polling_enabled,
        "allowed_domains": config.allowed_domains,
        "webhook_token": config.webhook_token,
        "webhook_url": "/api/v1/inbound/email/",
        "imap_configured": bool(config.imap_host and config.imap_user),
        "last_polled_at": config.last_polled_at,
        "last_error": config.last_error,
    }


def _inbound_email_payload(record):
    return {
        "id": record.id,
        "message_id": record.message_id,
        "sender": record.sender,
        "sender_name": record.sender_name,
        "recipient": record.recipient,
        "subject": record.subject,
        "action": record.action,
        "action_label": record.get_action_display(),
        "detail": record.detail,
        "ticket": (
            {"id": record.ticket.id, "number": record.ticket.number, "title": record.ticket.title}
            if record.ticket_id else None
        ),
        "created_at": record.created_at,
    }


class InboundEmailConfigView(APIView):
    """Consultation / modification de la boîte email entrante (settings.manage)."""
    permission_classes = [RBACPermission]
    required_perm = "settings.manage"

    def get(self, request):
        return Response(_inbound_config_payload(InboundEmailConfig.load()))

    def patch(self, request):
        config = InboundEmailConfig.load()
        data = request.data if isinstance(request.data, dict) else {}
        errors = {}

        if "address" in data:
            addr = str(data.get("address") or "").strip().lower()
            try:
                validate_email(addr)
                config.address = addr
            except DjangoValidationError:
                errors["address"] = "Adresse email invalide."
        if "imap_host" in data:
            config.imap_host = str(data.get("imap_host") or "").strip()[:255]
        if "imap_port" in data:
            try:
                port = int(data.get("imap_port"))
                if not 1 <= port <= 65535:
                    raise ValueError
                config.imap_port = port
            except (TypeError, ValueError):
                errors["imap_port"] = "Port invalide (1 à 65535)."
        if "imap_user" in data:
            config.imap_user = str(data.get("imap_user") or "").strip()[:255]
        if "imap_password" in data:
            pwd = str(data.get("imap_password") or "")
            if pwd:
                config.imap_password = pwd[:255]
        if data.get("clear_imap_password"):
            config.imap_password = ""
        if "imap_ssl" in data:
            config.imap_ssl = bool(data.get("imap_ssl"))
        if "imap_folder" in data:
            folder = str(data.get("imap_folder") or "").strip()[:120] or "INBOX"
            config.imap_folder = folder
        if "polling_enabled" in data:
            config.polling_enabled = bool(data.get("polling_enabled"))
        if "allowed_domains" in data:
            raw = data.get("allowed_domains") or []
            if isinstance(raw, str):
                raw = re.split(r"[,\s]+", raw)
            if not isinstance(raw, (list, tuple)):
                errors["allowed_domains"] = "Liste de domaines attendue."
            else:
                domains = []
                for item in raw:
                    dom = str(item).strip().lower().lstrip("@")
                    if not dom:
                        continue
                    if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", dom):
                        errors.setdefault("allowed_domains", f"Domaine invalide : {dom}.")
                        continue
                    if dom not in domains:
                        domains.append(dom)
                config.allowed_domains = ",".join(domains)
        if data.get("regenerate_token"):
            config.webhook_token = secrets.token_urlsafe(32)

        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)
        config.save()
        audit.log(request.user, "inbound_email.config_updated", "settings", "inbound_email", {
            "address": config.address,
            "imap_host": config.imap_host,
            "polling_enabled": config.polling_enabled,
            "regenerated_token": bool(data.get("regenerate_token")),
        }, client_ip(request))
        return Response(_inbound_config_payload(config))


class InboundEmailConfigTestView(APIView):
    permission_classes = [RBACPermission]
    required_perm = "settings.manage"

    def post(self, request):
        config = InboundEmailConfig.load()
        ok, error = ticket_tasks.test_connection(config)
        if not ok and error in ("Renseignez le serveur IMAP et l'utilisateur.",):
            return Response({"ok": False, "error": error}, status=status.HTTP_400_BAD_REQUEST)
        if not ok:
            config.last_error = error[:2000]
            config.save(update_fields=["last_error", "updated_at"])
        return Response({"ok": ok, "error": error})


class InboundEmailListView(APIView):
    permission_classes = [RBACPermission]
    required_perm = "settings.manage"

    def get(self, request):
        try:
            limit = int(request.query_params.get("limit") or 50)
        except (TypeError, ValueError):
            limit = 50
        limit = max(1, min(limit, 200))
        rows = InboundEmail.objects.select_related("ticket").order_by("-created_at")[:limit]
        return Response([_inbound_email_payload(r) for r in rows])


class InboundEmailWebhookView(APIView):
    """Point d'entrée HTTP pour les emails entrants (relais SMTP / provider avec jeton partagé).

    Accepte :
    - `Content-Type: message/rfc822` (message brut RFC822 / .eml)
    - JSON `{from_email, from_name, subject, body, message_id?, attachments?: [{filename, content_type, content_base64}]}`
    - formulaire type Mailgun (`from`/`sender`, `subject`, `body-plain`, `message-id`)
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        config = InboundEmailConfig.load()
        token = request.headers.get("X-Inbound-Token") or request.query_params.get("token") or ""
        if not config.webhook_token:
            raise PermissionDenied("Aucun jeton d'entrée email configuré.")
        if not token or not hmac.compare_digest(str(token), str(config.webhook_token)):
            raise PermissionDenied("Jeton d'entrée email invalide.")

        content_type = (request.content_type or "").lower()
        if "message/rfc822" in content_type or "application/email" in content_type:
            raw = request.body or b""
            if not raw:
                return Response({"detail": "Message vide."}, status=status.HTTP_400_BAD_REQUEST)
            data = inbound_email.parse_raw_email(raw)
            record, duplicate = inbound_email.ingest_email(data, raw=raw)
        else:
            if content_type.startswith("application/x-www-form-urlencoded") or content_type.startswith("multipart/form-data"):
                p = request.data
                payload = {
                    "from": p.get("sender") or p.get("from") or "",
                    "from_email": p.get("from_email") or "",
                    "subject": p.get("subject") or "",
                    "body": p.get("body-plain") or p.get("stripped-text") or p.get("body") or "",
                    "message_id": p.get("message-id") or p.get("message_id") or "",
                }
            else:
                payload = request.data if isinstance(request.data, dict) else {}
                if "plain" not in payload and "body-plain" in payload:
                    payload = {**payload, "body": payload.get("body-plain") or payload.get("stripped-text") or ""}
            data = inbound_email.payload_to_email_data(payload)
            if "@" not in data["sender"] or not data["body"]:
                return Response({"detail": "Champs requis : expéditeur valide et corps du message."}, status=status.HTTP_400_BAD_REQUEST)
            record, duplicate = inbound_email.ingest_email(data)

        response = {
            "status": record.action,
            "action": record.action,
            "duplicate": bool(duplicate),
            "ticket_id": record.ticket_id,
            "ticket_number": record.ticket.number if record.ticket_id else None,
            "message": record.detail,
        }
        code = status.HTTP_201_CREATED if (record.action == "ticket_created" and not duplicate) else status.HTTP_200_OK
        return Response(response, status=code)
