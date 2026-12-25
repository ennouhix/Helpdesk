from rest_framework.routers import DefaultRouter

from apps.sla.views import CalendarViewSet, HolidayViewSet, SLAPolicyViewSet

router = DefaultRouter()
router.register("sla-policies", SLAPolicyViewSet, basename="sla-policy")
router.register("calendars", CalendarViewSet, basename="calendar")
router.register("holidays", HolidayViewSet, basename="holiday")
urlpatterns = router.urls
