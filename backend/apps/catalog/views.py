from django.db.models import Count, Q
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError

from apps.audit import services as audit
from apps.catalog.models import Service, ServiceCategory
from apps.catalog.serializers import ServiceCategorySerializer, ServiceSerializer
from apps.core.permissions import RBACPermission, user_has_perm
from apps.core.utils import client_ip


class ServiceCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = ServiceCategorySerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["catalog.view", "catalog.manage"],
        "retrieve": ["catalog.view", "catalog.manage"],
        "create": "catalog.manage",
        "update": "catalog.manage",
        "partial_update": "catalog.manage",
        "destroy": "catalog.manage",
    }
    queryset = ServiceCategory.objects.annotate(service_count_ann=Count("services")).all()
    search_fields = ["name", "description"]
    ordering_fields = ["order", "name", "created_at"]

    def get_queryset(self):
        qs = super().get_queryset()
        if not user_has_perm(self.request.user, "catalog.manage"):
            qs = qs.filter(is_active=True)
        return qs.order_by("order", "name")

    def perform_create(self, serializer):
        category = serializer.save()
        audit.log(self.request.user, "catalog.category_created", "service_category", category.pk, {"name": category.name}, client_ip(self.request))

    def perform_update(self, serializer):
        category = serializer.save()
        audit.log(self.request.user, "catalog.category_updated", "service_category", category.pk, {"name": category.name}, client_ip(self.request))

    def perform_destroy(self, instance):
        if instance.services.exists():
            raise ValidationError("Impossible de supprimer une catégorie contenant des services.")
        audit.log(self.request.user, "catalog.category_deleted", "service_category", instance.pk, {"name": instance.name}, client_ip(self.request))
        instance.delete()


class ServiceViewSet(viewsets.ModelViewSet):
    serializer_class = ServiceSerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["catalog.view", "catalog.manage"],
        "retrieve": ["catalog.view", "catalog.manage"],
        "create": "catalog.manage",
        "update": "catalog.manage",
        "partial_update": "catalog.manage",
        "destroy": "catalog.manage",
    }
    queryset = (
        Service.objects.select_related("category", "default_team", "default_category", "default_category__parent")
        .prefetch_related("fields")
        .all()
    )
    filterset_fields = ["category", "is_active", "is_public", "requires_approval"]
    search_fields = ["name", "description", "instructions"]
    ordering_fields = ["order", "name", "created_at"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if not user_has_perm(user, "catalog.manage"):
            qs = qs.filter(
                Q(category__isnull=True) | Q(category__is_active=True),
                is_active=True,
            )
            if not user_has_perm(user, "ticket.view_all"):
                qs = qs.filter(is_public=True)
        return qs.order_by("order", "name")

    def perform_create(self, serializer):
        service = serializer.save()
        audit.log(self.request.user, "catalog.service_created", "service", service.pk, {"name": service.name}, client_ip(self.request))

    def perform_update(self, serializer):
        service = serializer.save()
        audit.log(self.request.user, "catalog.service_updated", "service", service.pk, {"name": service.name}, client_ip(self.request))

    def perform_destroy(self, instance):
        if instance.tickets.exists():
            raise ValidationError("Impossible de supprimer un service utilisé par des tickets (désactivez-le).")
        audit.log(self.request.user, "catalog.service_deleted", "service", instance.pk, {"name": instance.name}, client_ip(self.request))
        instance.delete()
