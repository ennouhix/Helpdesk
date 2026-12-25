from django.db.models import CharField, F, Q
from django.db.models.functions import Cast
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.audit import services as audit
from apps.core.permissions import RBACPermission, user_has_perm
from apps.core.utils import client_ip
from apps.knowledge.models import Article, ArticleFeedback, KBCategory
from apps.knowledge.serializers import (
    ArticleListSerializer,
    ArticleSerializer,
    KBCategorySerializer,
)


class KBCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = KBCategorySerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "create": "kb.manage",
        "update": "kb.manage",
        "partial_update": "kb.manage",
        "destroy": "kb.manage",
    }
    queryset = KBCategory.objects.all()
    search_fields = ["name"]


class ArticleViewSet(viewsets.ModelViewSet):
    permission_classes = [RBACPermission]
    perm_map = {
        "create": "kb.manage",
        "update": "kb.manage",
        "partial_update": "kb.manage",
        "destroy": "kb.manage",
        "feedback": "kb.view",
    }
    filterset_fields = ["category", "status", "is_public", "problem"]
    search_fields = ["title", "summary", "body"]
    ordering_fields = ["updated_at", "views", "helpful_count", "created_at"]

    def get_serializer_class(self):
        return ArticleListSerializer if self.action == "list" else ArticleSerializer

    def get_queryset(self):
        qs = Article.objects.select_related("author", "category", "problem")
        user = self.request.user
        is_manager = user_has_perm(user, "kb.manage")
        if not is_manager and not user_has_perm(user, "ticket.view_all"):
            qs = qs.filter(is_public=True, status="published")
        elif not is_manager and self.action in ("list", "retrieve"):
            # agents/auditeurs : publiés + internes, brouillons masqués sauf paramètre
            qs = qs.exclude(status="archived") if not self.request.query_params.get("include_archived") else qs
        q = self.request.query_params.get("q")
        if q:
            qs = qs.annotate(tags_text=Cast("tags", CharField())).filter(
                Q(title__icontains=q) | Q(summary__icontains=q) | Q(body__icontains=q) | Q(tags_text__icontains=q)
            )
        return qs

    def retrieve(self, request, *args, **kwargs):
        article = self.get_object()
        Article.objects.filter(pk=article.pk).update(views=F("views") + 1)
        article.refresh_from_db(fields=["views"])
        return Response(ArticleSerializer(article, context={"request": request}).data)

    def perform_create(self, serializer):
        article = serializer.save(author=self.request.user)
        audit.log(self.request.user, "kb.article_created", "article", article.pk, {"title": article.title}, client_ip(self.request))

    def perform_update(self, serializer):
        article = serializer.save()
        audit.log(self.request.user, "kb.article_updated", "article", article.pk, {"title": article.title}, client_ip(self.request))

    def perform_destroy(self, instance):
        audit.log(self.request.user, "kb.article_deleted", "article", instance.pk, {"title": instance.title}, client_ip(self.request))
        instance.delete()

    @action(detail=True, methods=["post"])
    def feedback(self, request, pk=None):
        article = self.get_object()
        if "is_helpful" not in request.data:
            raise ValidationError({"is_helpful": "Champ booléen requis."})
        is_helpful = bool(request.data.get("is_helpful"))
        fb, created = ArticleFeedback.objects.update_or_create(
            article=article, user=request.user, defaults={"is_helpful": is_helpful}
        )
        Article.objects.filter(pk=article.pk).update(
            helpful_count=ArticleFeedback.objects.filter(article=article, is_helpful=True).count(),
            not_helpful_count=ArticleFeedback.objects.filter(article=article, is_helpful=False).count(),
        )
        article.refresh_from_db(fields=["helpful_count", "not_helpful_count"])
        return Response(ArticleSerializer(article, context={"request": request}).data)
