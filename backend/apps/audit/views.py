from rest_framework import filters, viewsets

from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer
from apps.core.permissions import RBACPermission


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [RBACPermission]
    perm_map = {"list": "audit.view", "retrieve": "audit.view"}
    queryset = AuditLog.objects.select_related("user").all()
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["action", "entity_type", "entity_id", "user__email"]
    ordering_fields = ["created_at", "action"]
