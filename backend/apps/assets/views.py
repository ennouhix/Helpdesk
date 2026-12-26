from datetime import date, timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.assets.models import Asset, AssetAssignment, AssetHistory, AssetRelation
from apps.assets.serializers import AssetSerializer, serialize_relation_simple, serialize_relations
from apps.assets.services import compute_impact, would_create_cycle
from apps.audit import services as audit
from apps.core.permissions import RBACPermission, user_has_perm
from apps.core.utils import client_ip

OPEN_EXCLUDED = ["resolved", "closed"]


class AssetViewSet(viewsets.ModelViewSet):
    serializer_class = AssetSerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": "asset.view",
        "retrieve": "asset.view",
        "create": "asset.manage",
        "update": "asset.manage",
        "partial_update": "asset.manage",
        "destroy": "asset.manage",
        "assign": ["asset.assign", "asset.manage"],
        "unassign": ["asset.assign", "asset.manage"],
        "tickets": "asset.view",
        "status": "asset.manage",
        "relations": "asset.view",
        "relation_detail": "asset.manage",
        "impact": "asset.view",
    }
    queryset = (
        Asset.objects.select_related("assigned_to", "department")
        .prefetch_related(
            "history", "assignments", "assignments__user",
            "outgoing_relations__related_asset", "outgoing_relations__created_by",
            "incoming_relations__asset", "incoming_relations__created_by",
        )
        .annotate(
            ticket_count_ann=Count("tickets", distinct=True),
            open_ticket_count_ann=Count(
                "tickets", filter=~Q(tickets__status__in=OPEN_EXCLUDED), distinct=True
            ),
            relation_count_ann=Count("outgoing_relations", distinct=True)
            + Count("incoming_relations", distinct=True),
        )
    )
    filterset_fields = ["asset_type", "status", "assigned_to", "department", "criticality"]
    search_fields = ["asset_tag", "name", "serial_number", "manufacturer", "model", "location", "vendor"]
    ordering_fields = ["created_at", "name", "asset_tag", "warranty_end", "license_expires", "criticality", "status"]

    def get_queryset(self):
        qs = super().get_queryset().order_by("-created_at")
        params = self.request.query_params
        today = date.today()
        if params.get("license_expiring") in ("1", "true", "True"):
            qs = qs.exclude(status__in=["retired", "lost"]).filter(
                license_expires__isnull=False, license_expires__lte=today + timedelta(days=30)
            )
        if params.get("warranty_expiring") in ("1", "true", "True"):
            qs = qs.exclude(status__in=["retired", "lost"]).filter(
                warranty_end__isnull=False, warranty_end__lte=today + timedelta(days=30)
            )
        if params.get("has_open_tickets") in ("1", "true", "True"):
            qs = qs.exclude(tickets__status__in=OPEN_EXCLUDED)
        if params.get("location"):
            qs = qs.filter(location__icontains=params["location"])
        return qs

    def _fresh(self, pk):
        return self.get_queryset().get(pk=pk)

    def _log_history(self, asset, actor, action_name, note):
        AssetHistory.objects.create(asset=asset, actor=actor, action=action_name, note=note)

    def perform_create(self, serializer):
        asset = serializer.save()
        self._log_history(asset, self.request.user, "created", f"Actif créé : {asset.name}")
        audit.log(self.request.user, "asset.created", "asset", asset.asset_tag, {"name": asset.name}, client_ip(self.request))

    def perform_update(self, serializer):
        asset = serializer.save()
        self._log_history(asset, self.request.user, "updated", "Actif modifié")
        audit.log(self.request.user, "asset.updated", "asset", asset.asset_tag, {}, client_ip(self.request))

    def perform_destroy(self, instance):
        if instance.tickets.exists():
            raise ValidationError({"detail": "Impossible de supprimer un actif lié à des tickets."})
        if instance.outgoing_relations.exists() or instance.incoming_relations.exists():
            raise ValidationError({"detail": "Supprimez d'abord ses relations CMDB avant de supprimer cet actif."})
        audit.log(self.request.user, "asset.deleted", "asset", instance.asset_tag, {"name": instance.name}, client_ip(self.request))
        instance.delete()

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        asset = self.get_object()
        if asset.status in ("retired", "lost"):
            raise ValidationError({"detail": "Impossible d'affecter un actif retiré ou perdu."})
        user_id = request.data.get("user_id")
        user = User.objects.filter(pk=user_id, is_active=True).first()
        if not user:
            raise ValidationError({"user_id": "Utilisateur introuvable."})
        if asset.assigned_to_id:
            AssetAssignment.objects.filter(asset=asset, user_id=asset.assigned_to_id, unassigned_at__isnull=True).update(unassigned_at=timezone.now())
        note = str(request.data.get("note", ""))[:240]
        with transaction.atomic():
            asset.assigned_to = user
            asset.status = "in_use"
            asset.retired_at = None
            asset.department = user.department or asset.department
            asset.save(update_fields=["assigned_to", "status", "retired_at", "department", "updated_at"])
            AssetAssignment.objects.create(asset=asset, user=user, note=note)
            self._log_history(asset, request.user, "assigned", f"Affecté à {user.get_full_name()}. {note}".strip())
        audit.log(request.user, "asset.assigned", "asset", asset.asset_tag, {"user": user.email}, client_ip(request))
        return Response(AssetSerializer(self._fresh(asset.pk)).data)

    @action(detail=True, methods=["post"])
    def unassign(self, request, pk=None):
        asset = self.get_object()
        if not asset.assigned_to_id:
            raise ValidationError({"detail": "Cet actif n'est affecté à personne."})
        previous = asset.assigned_to
        with transaction.atomic():
            AssetAssignment.objects.filter(asset=asset, user=previous, unassigned_at__isnull=True).update(unassigned_at=timezone.now())
            asset.assigned_to = None
            asset.status = "in_stock"
            asset.save(update_fields=["assigned_to", "status", "updated_at"])
            self._log_history(asset, request.user, "unassigned", f"Désaffecté de {previous.get_full_name()}")
        audit.log(request.user, "asset.unassigned", "asset", asset.asset_tag, {"user": previous.email}, client_ip(request))
        return Response(AssetSerializer(self._fresh(asset.pk)).data)

    @action(detail=True, methods=["post"])
    def status(self, request, pk=None):
        """Cycle de vie : changement d'état contrôlé (règles métier + historique + audit)."""
        asset = self.get_object()
        target = request.data.get("status")
        labels = dict(Asset.STATUS_CHOICES)
        if target not in labels:
            raise ValidationError({"status": "État invalide."})
        if target == asset.status:
            raise ValidationError({"status": "L'actif est déjà dans cet état."})
        note = str(request.data.get("note", "")).strip()[:400]
        if target == "in_use" and not asset.assigned_to_id:
            raise ValidationError({"status": "Affectez d'abord l'actif à un collaborateur avant de le mettre en service."})
        open_qs = asset.tickets.exclude(status__in=OPEN_EXCLUDED)
        if target in ("retired", "lost") and open_qs.exists():
            count = open_qs.count()
            raise ValidationError({
                "status": f"Impossible de passer cet actif en « {labels[target]} » : {count} ticket(s) encore ouvert(s) y sont liés."
            })
        old_label = asset.get_status_display()
        old_status = asset.status
        now = timezone.now()
        with transaction.atomic():
            if target in ("in_stock", "retired", "lost") and asset.assigned_to_id:
                previous = asset.assigned_to
                AssetAssignment.objects.filter(asset=asset, user=previous, unassigned_at__isnull=True).update(unassigned_at=now)
                asset.assigned_to = None
                self._log_history(asset, request.user, "unassigned", f"Désaffecté automatiquement de {previous.get_full_name()} (changement d'état)")
            asset.status = target
            asset.retired_at = now if target in ("retired", "lost") else None
            update_fields = ["status", "assigned_to", "retired_at", "updated_at"]
            asset.save(update_fields=update_fields)
            detail = f"État : {old_label} → {labels[target]}"
            if note:
                detail += f". {note}"
            self._log_history(asset, request.user, "status_changed", detail)
        audit.log(
            request.user, "asset.status_changed", "asset", asset.asset_tag,
            {"from": old_status, "to": target, "note": note}, client_ip(request),
        )
        return Response(AssetSerializer(self._fresh(asset.pk)).data)

    @action(detail=True, methods=["get", "post"])
    def relations(self, request, pk=None):
        asset = self.get_object()
        if request.method == "GET":
            return Response({"results": serialize_relations(asset)})
        if not user_has_perm(request.user, "asset.manage"):
            raise PermissionDenied("Vous n'avez pas la permission de gérer les relations CMDB.")
        related_id = request.data.get("related_asset")
        try:
            related_id = int(related_id)
        except (TypeError, ValueError):
            raise ValidationError({"related_asset": "Actif cible introuvable."})
        related = Asset.objects.filter(pk=related_id).first()
        if not related:
            raise ValidationError({"related_asset": "Actif cible introuvable."})
        if related.pk == asset.pk:
            raise ValidationError({"related_asset": "Un actif ne peut pas être lié à lui-même."})
        relation_type = request.data.get("relation_type") or "depends_on"
        if relation_type not in dict(AssetRelation.RELATION_TYPE_CHOICES):
            raise ValidationError({"relation_type": "Type de relation invalide."})
        if AssetRelation.objects.filter(asset=asset, related_asset=related, relation_type=relation_type).exists():
            raise ValidationError({"related_asset": "Cette relation existe déjà."})
        if would_create_cycle(asset.pk, related.pk):
            raise ValidationError({"related_asset": "Cette relation créerait une boucle de dépendances."})
        note = str(request.data.get("note", "")).strip()[:240]
        with transaction.atomic():
            rel = AssetRelation.objects.create(
                asset=asset, related_asset=related, relation_type=relation_type,
                note=note, created_by=request.user,
            )
            self._log_history(asset, request.user, "relation_added", f"{rel.get_relation_type_display()} {related.asset_tag} — {related.name}")
            self._log_history(related, request.user, "relation_added", f"{asset.asset_tag} — {asset.name} {rel.get_relation_type_display().lower()} cet actif")
        audit.log(
            request.user, "asset.relation_created", "asset", asset.asset_tag,
            {"to": related.asset_tag, "type": relation_type}, client_ip(request),
        )
        return Response(AssetSerializer(self._fresh(asset.pk)).data, status=201)

    @action(detail=True, methods=["delete"], url_path=r"relations/(?P<relation_id>[^/.]+)")
    def relation_detail(self, request, pk=None, relation_id=None):
        asset = self.get_object()
        relation = (
            AssetRelation.objects.filter(pk=relation_id)
            .filter(Q(asset=asset) | Q(related_asset=asset))
            .select_related("asset", "related_asset")
            .first()
        )
        if not relation:
            raise NotFound("Relation introuvable.")
        other = relation.related_asset if relation.asset_id == asset.id else relation.asset
        label = relation.get_relation_type_display()
        with transaction.atomic():
            self._log_history(asset, request.user, "relation_removed", f"Relation supprimée : {label} {other.asset_tag} — {other.name}")
            self._log_history(other, request.user, "relation_removed", f"Relation supprimée avec {asset.asset_tag} — {asset.name}")
            relation.delete()
        audit.log(
            request.user, "asset.relation_deleted", "asset", asset.asset_tag,
            {"to": other.asset_tag, "type": label}, client_ip(request),
        )
        return Response(AssetSerializer(self._fresh(asset.pk)).data)

    @action(detail=True, methods=["get"])
    def impact(self, request, pk=None):
        asset = self.get_object()
        return Response(compute_impact(asset))

    @action(detail=True, methods=["get"])
    def tickets(self, request, pk=None):
        asset = self.get_object()
        from apps.tickets.serializers import TicketListSerializer

        qs = asset.tickets.select_related("requester", "assignee", "team", "category", "service").order_by("-created_at")
        if request.query_params.get("open") in ("1", "true", "True"):
            qs = qs.exclude(status__in=OPEN_EXCLUDED)
        return Response(TicketListSerializer(qs, many=True).data)
