from django.db import transaction
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.assets.models import Asset, AssetAssignment, AssetHistory
from apps.assets.serializers import AssetSerializer
from apps.audit import services as audit
from apps.core.permissions import RBACPermission, user_has_perm
from apps.core.utils import client_ip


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
    }
    queryset = Asset.objects.select_related("assigned_to", "department").prefetch_related("history", "assignments", "assignments__user")
    filterset_fields = ["asset_type", "status", "assigned_to", "department"]
    search_fields = ["asset_tag", "name", "serial_number", "manufacturer", "model", "location"]
    ordering_fields = ["created_at", "name", "asset_tag", "warranty_end"]

    def perform_create(self, serializer):
        asset = serializer.save()
        AssetHistory.objects.create(asset=asset, actor=self.request.user, action="created", note=f"Actif créé : {asset.name}")
        audit.log(self.request.user, "asset.created", "asset", asset.asset_tag, {"name": asset.name}, client_ip(self.request))

    def perform_update(self, serializer):
        asset = serializer.save()
        AssetHistory.objects.create(asset=asset, actor=self.request.user, action="updated", note="Actif modifié")
        audit.log(self.request.user, "asset.updated", "asset", asset.asset_tag, {}, client_ip(self.request))

    def perform_destroy(self, instance):
        if instance.tickets.exists():
            raise ValidationError({"detail": "Impossible de supprimer un actif lié à des tickets."})
        audit.log(self.request.user, "asset.deleted", "asset", instance.asset_tag, {"name": instance.name}, client_ip(self.request))
        instance.delete()

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        asset = self.get_object()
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
            asset.department = user.department or asset.department
            asset.save(update_fields=["assigned_to", "status", "department", "updated_at"])
            AssetAssignment.objects.create(asset=asset, user=user, note=note)
            AssetHistory.objects.create(asset=asset, actor=request.user, action="assigned", note=f"Affecté à {user.get_full_name()}. {note}".strip())
        audit.log(request.user, "asset.assigned", "asset", asset.asset_tag, {"user": user.email}, client_ip(request))
        return Response(AssetSerializer(self.get_queryset().get(pk=asset.pk)).data)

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
            AssetHistory.objects.create(asset=asset, actor=request.user, action="unassigned", note=f"Désaffecté de {previous.get_full_name()}")
        audit.log(request.user, "asset.unassigned", "asset", asset.asset_tag, {"user": previous.email}, client_ip(request))
        return Response(AssetSerializer(self.get_queryset().get(pk=asset.pk)).data)

    @action(detail=True, methods=["get"])
    def tickets(self, request, pk=None):
        asset = self.get_object()
        from apps.tickets.serializers import TicketListSerializer

        return Response(TicketListSerializer(asset.tickets.select_related("requester", "assignee", "team", "category"), many=True).data)
