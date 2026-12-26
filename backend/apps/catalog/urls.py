from rest_framework.routers import DefaultRouter

from apps.catalog.views import ServiceCategoryViewSet, ServiceViewSet

router = DefaultRouter()
router.register("catalog/services", ServiceViewSet, basename="service")
router.register("catalog/categories", ServiceCategoryViewSet, basename="service-category")
urlpatterns = router.urls
