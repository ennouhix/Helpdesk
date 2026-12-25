from rest_framework.routers import DefaultRouter

from apps.knowledge.views import ArticleViewSet, KBCategoryViewSet

router = DefaultRouter()
router.register("kb/articles", ArticleViewSet, basename="article")
router.register("kb/categories", KBCategoryViewSet, basename="kb-category")
urlpatterns = router.urls
