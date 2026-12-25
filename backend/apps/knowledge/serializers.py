from rest_framework import serializers

from apps.accounts.serializers import UserLightSerializer
from apps.knowledge.models import Article, KBCategory


class KBCategorySerializer(serializers.ModelSerializer):
    article_count = serializers.SerializerMethodField()

    class Meta:
        model = KBCategory
        fields = ["id", "name", "description", "is_public", "article_count"]

    def get_article_count(self, obj):
        return obj.articles.count()


class ArticleListSerializer(serializers.ModelSerializer):
    author = UserLightSerializer(read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    helpful_percent = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = [
            "id", "title", "slug", "summary", "category", "category_name", "author",
            "is_public", "status", "tags", "views", "helpful_count", "not_helpful_count",
            "helpful_percent", "created_at", "updated_at",
        ]

    def get_helpful_percent(self, obj):
        total = obj.helpful_count + obj.not_helpful_count
        if not total:
            return None
        return round(obj.helpful_count * 100 / total)


class ArticleSerializer(serializers.ModelSerializer):
    author = UserLightSerializer(read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    helpful_percent = serializers.SerializerMethodField()
    my_feedback = serializers.SerializerMethodField()
    problem_number = serializers.CharField(source="problem.number", read_only=True, default=None)

    class Meta:
        model = Article
        fields = [
            "id", "title", "slug", "summary", "body", "category", "category_name", "author",
            "is_public", "status", "tags", "views", "helpful_count", "not_helpful_count",
            "helpful_percent", "my_feedback", "problem", "problem_number", "created_at", "updated_at",
        ]
        read_only_fields = ["slug", "author", "views", "helpful_count", "not_helpful_count", "created_at", "updated_at"]

    def get_helpful_percent(self, obj):
        total = obj.helpful_count + obj.not_helpful_count
        if not total:
            return None
        return round(obj.helpful_count * 100 / total)

    def get_my_feedback(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        fb = obj.feedbacks.filter(user=request.user).first()
        return fb.is_helpful if fb else None

    def validate_title(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError("Titre trop court.")
        return value.strip()

    def validate_tags(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Liste de tags attendue.")
        return [str(t).strip()[:40] for t in value if str(t).strip()][:15]
