import django_filters
from django.db.models import Q
from django.utils import timezone

from apps.tickets.models import Ticket


class TicketFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(method="filter_multi")
    priority = django_filters.CharFilter(method="filter_multi")
    type = django_filters.CharFilter(method="filter_multi")
    category = django_filters.NumberFilter(field_name="category_id")
    subcategory = django_filters.NumberFilter(field_name="subcategory_id")
    team = django_filters.NumberFilter(field_name="team_id")
    assignee = django_filters.CharFilter(method="filter_assignee")
    requester = django_filters.NumberFilter(field_name="requester_id")
    created_after = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_before = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="lte")
    open = django_filters.BooleanFilter(method="filter_open")
    overdue = django_filters.BooleanFilter(method="filter_overdue")
    sla_breached = django_filters.BooleanFilter(method="filter_sla_breached")
    unassigned = django_filters.BooleanFilter(method="filter_unassigned")
    mine = django_filters.BooleanFilter(method="filter_mine")
    exclude_merged = django_filters.BooleanFilter(method="filter_exclude_merged")
    is_major = django_filters.BooleanFilter(field_name="is_major")
    approval_status = django_filters.CharFilter(field_name="approval_status")
    service = django_filters.NumberFilter(field_name="service_id")
    pending_approval = django_filters.BooleanFilter(method="filter_pending_approval")

    class Meta:
        model = Ticket
        fields = ["status", "priority", "type", "category", "team", "assignee", "requester", "source"]

    def filter_multi(self, qs, name, value):
        values = [v.strip() for v in str(value).split(",") if v.strip()]
        return qs.filter(**{f"{name}__in": values})

    def filter_assignee(self, qs, name, value):
        if value in ("", "null", "none", "unassigned"):
            return qs.filter(assignee__isnull=True)
        try:
            return qs.filter(assignee_id=int(value))
        except (TypeError, ValueError):
            return qs.none()

    def filter_open(self, qs, name, value):
        open_statuses = ["new", "qualification", "open", "assigned", "in_progress", "pending"]
        return qs.filter(status__in=open_statuses) if value else qs.exclude(status__in=open_statuses)

    def filter_overdue(self, qs, name, value):
        now = timezone.now()
        cond = Q(resolution_breached=True) | Q(
            resolution_due_at__lt=now, resolved_at__isnull=True, resolution_breached=False,
            status__in=["new", "qualification", "open", "assigned", "in_progress", "pending"],
        )
        return qs.filter(cond) if value else qs.exclude(cond)

    def filter_sla_breached(self, qs, name, value):
        cond = Q(resolution_breached=True) | Q(response_breached=True)
        return qs.filter(cond) if value else qs.exclude(cond)

    def filter_unassigned(self, qs, name, value):
        return qs.filter(assignee__isnull=True) if value else qs.filter(assignee__isnull=False)

    def filter_mine(self, qs, name, value):
        user = self.request.user if self.request else None
        if not user or not user.is_authenticated:
            return qs
        if value:
            return qs.filter(Q(assignee=user) | Q(requester=user))
        return qs

    def filter_pending_approval(self, qs, name, value):
        return qs.filter(approval_status="pending") if value else qs.exclude(approval_status="pending")

    def filter_exclude_merged(self, qs, name, value):
        return qs.filter(merged_into__isnull=True) if value else qs
