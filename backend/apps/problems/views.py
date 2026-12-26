from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.audit import services as audit
from apps.core.permissions import RBACPermission
from apps.core.utils import client_ip
from apps.notifications.services import notify
from apps.problems.models import Problem
from apps.problems.serializers import ProblemSerializer
from apps.tickets.models import Ticket


class ProblemViewSet(viewsets.ModelViewSet):
    serializer_class = ProblemSerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["problem.manage", "problem.view", "ticket.view_all"],
        "retrieve": ["problem.manage", "problem.view", "ticket.view_all"],
        "create": "problem.manage",
        "update": "problem.manage",
        "partial_update": "problem.manage",
        "destroy": "problem.manage",
        "link_incidents": "problem.manage",
        "unlink_incident": "problem.manage",
        "publish": "problem.manage",
        "recurring": ["problem.manage", "ticket.view_all"],
    }
    queryset = Problem.objects.select_related("owner", "category", "category__parent").prefetch_related("tickets")
    filterset_fields = ["status", "priority", "category", "owner", "is_published"]
    search_fields = ["number", "title", "description", "root_cause"]
    ordering_fields = ["created_at", "priority", "status"]

    def perform_create(self, serializer):
        problem = serializer.save(created_by=self.request.user, owner=serializer.validated_data.get("owner") or self.request.user)
        audit.log(self.request.user, "problem.created", "problem", problem.number, {"title": problem.title}, client_ip(self.request))

    def perform_destroy(self, instance):
        instance.tickets.update(problem=None)
        audit.log(self.request.user, "problem.deleted", "problem", instance.number, {}, client_ip(self.request))
        instance.delete()

    @action(detail=True, methods=["post"], url_path="incidents")
    def link_incidents(self, request, pk=None):
        problem = self.get_object()
        ticket_ids = request.data.get("ticket_ids") or []
        if not isinstance(ticket_ids, list):
            raise ValidationError({"ticket_ids": "Liste d'identifiants attendue."})
        tickets = Ticket.objects.filter(pk__in=ticket_ids)
        if not tickets.exists():
            raise ValidationError({"ticket_ids": "Aucun ticket valide."})
        count = tickets.update(problem=problem)
        for t in tickets:
            t.history.create(actor=request.user, action="problem_linked", field="problem", old_value="", new_value=problem.number)
        if problem.status == "identified":
            problem.status = "investigating"
            problem.save(update_fields=["status", "updated_at"])
        audit.log(request.user, "problem.incidents_linked", "problem", problem.number, {"count": count}, client_ip(request))
        return Response(ProblemSerializer(self.get_queryset().get(pk=problem.pk)).data)

    @action(detail=True, methods=["post"], url_path=r"incidents/(?P<ticket_id>[0-9]+)/unlink")
    def unlink_incident(self, request, pk=None, ticket_id=None):
        problem = self.get_object()
        ticket = problem.tickets.filter(pk=ticket_id).first()
        if not ticket:
            raise ValidationError({"detail": "Incident non lié à ce problème."})
        ticket.problem = None
        ticket.save(update_fields=["problem", "updated_at"])
        ticket.history.create(actor=request.user, action="problem_unlinked", field="problem", old_value=problem.number, new_value="")
        return Response(ProblemSerializer(self.get_queryset().get(pk=problem.pk)).data)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        """Publie l'erreur connue en article KB public ou interne."""
        from apps.knowledge.models import Article, KBCategory

        problem = self.get_object()
        if not problem.root_cause and not problem.workaround:
            raise ValidationError({"detail": "Renseignez au moins la cause racine ou la solution temporaire avant publication."})
        kb_cat = None
        if problem.category_id:
            kb_cat, _ = KBCategory.objects.get_or_create(name=problem.category.name)
        body = []
        body.append("## Description\n" + (problem.description or problem.title))
        if problem.root_cause:
            body.append("## Cause racine\n" + problem.root_cause)
        if problem.workaround:
            body.append("## Solution temporaire\n" + problem.workaround)
        if problem.permanent_fix:
            body.append("## Solution définitive\n" + problem.permanent_fix)
        is_public = bool(request.data.get("is_public", True))
        payload = {
            "title": f"[Erreur connue] {problem.title}",
            "summary": (problem.workaround or problem.root_cause)[:300],
            "body": "\n\n".join(body),
            "category": kb_cat,
            "is_public": is_public,
            "status": "published",
            "tags": ["erreur connue", problem.number.lower()],
        }
        # Publication idempotente : on met à jour l'article existant au lieu d'en créer un doublon.
        article = Article.objects.filter(problem=problem).order_by("-id").first()
        created = article is None
        if created:
            article = Article.objects.create(author=request.user, problem=problem, **payload)
        else:
            for field, value in payload.items():
                setattr(article, field, value)
            article.save()
        problem.is_published = True
        if problem.status in ("identified", "investigating"):
            problem.status = "known_error"
        problem.save(update_fields=["is_published", "status", "updated_at"])
        audit.log(
            request.user,
            "problem.published",
            "problem",
            problem.number,
            {"article": article.id, "updated": not created},
            client_ip(request),
        )
        return Response(
            {"problem": ProblemSerializer(self.get_queryset().get(pk=problem.pk)).data, "article_id": article.id},
            status=201 if created else 200,
        )

    def perform_update(self, serializer):
        problem = serializer.save()
        if problem.root_cause and problem.workaround and problem.status in ("identified", "investigating"):
            problem.status = "known_error"
            problem.save(update_fields=["status"])
        if problem.permanent_fix and problem.status in ("identified", "investigating", "known_error", "workaround"):
            problem.status = "resolved"
            problem.resolved_at = timezone.now()
            problem.save(update_fields=["status", "resolved_at"])
        audit.log(self.request.user, "problem.updated", "problem", problem.number, {}, client_ip(self.request))

    @action(detail=False, methods=["get"])
    def recurring(self, request):
        from apps.ai import services as ai

        clusters = ai.detect_recurring()
        return Response({"clusters": clusters})
