from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit import services as audit
from apps.core.permissions import RBACPermission
from apps.core.utils import client_ip
from apps.sla.models import Calendar, Holiday, SLAPolicy
from apps.sla.serializers import CalendarSerializer, HolidaySerializer, SLAPolicySerializer
from apps.sla.services import default_calendar
from apps.sla.tasks import sweep_sla


class SLAPolicyViewSet(viewsets.ModelViewSet):
    serializer_class = SLAPolicySerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["sla.manage", "ticket.view_all"],
        "retrieve": ["sla.manage", "ticket.view_all"],
        "create": "sla.manage",
        "update": "sla.manage",
        "partial_update": "sla.manage",
        "destroy": "sla.manage",
        "sweep": "sla.manage",
    }
    queryset = SLAPolicy.objects.select_related("category", "calendar").all()
    filterset_fields = ["priority", "category", "is_active"]

    def perform_create(self, serializer):
        if not serializer.validated_data.get("calendar"):
            serializer.save(calendar=default_calendar())
        else:
            serializer.save()
        audit.log(self.request.user, "sla_policy.created", "sla_policy", serializer.instance.pk, {"name": serializer.instance.name}, client_ip(self.request))

    def perform_update(self, serializer):
        serializer.save()
        audit.log(self.request.user, "sla_policy.updated", "sla_policy", serializer.instance.pk, {"name": serializer.instance.name}, client_ip(self.request))

    @action(detail=False, methods=["post"])
    def sweep(self, request):
        result = sweep_sla()
        return Response(result)


class CalendarViewSet(viewsets.ModelViewSet):
    serializer_class = CalendarSerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["sla.manage", "cab.manage"],
        "retrieve": ["sla.manage", "cab.manage"],
        "create": "calendar.manage",
        "update": "calendar.manage",
        "partial_update": "calendar.manage",
        "destroy": "calendar.manage",
        "add_holiday": "calendar.manage",
    }
    queryset = Calendar.objects.prefetch_related("holidays").all()

    @action(detail=True, methods=["post"], url_path="holidays")
    def add_holiday(self, request, pk=None):
        calendar = self.get_object()
        serializer = HolidaySerializer(data={**request.data, "calendar": calendar.pk})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit.log(request.user, "calendar.holiday_added", "calendar", calendar.pk, serializer.data, client_ip(request))
        return Response(CalendarSerializer(calendar).data, status=201)


class HolidayViewSet(viewsets.ModelViewSet):
    serializer_class = HolidaySerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["sla.manage", "cab.manage"],
        "retrieve": ["sla.manage", "cab.manage"],
        "create": "calendar.manage",
        "update": "calendar.manage",
        "partial_update": "calendar.manage",
        "destroy": "calendar.manage",
    }
    queryset = Holiday.objects.all()
    filterset_fields = ["calendar"]
