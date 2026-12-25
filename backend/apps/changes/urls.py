from rest_framework.routers import DefaultRouter

from apps.changes.views import CABMeetingViewSet, ChangeRequestViewSet

router = DefaultRouter()
router.register("changes", ChangeRequestViewSet, basename="change")
router.register("cab-meetings", CABMeetingViewSet, basename="cab")
urlpatterns = router.urls
