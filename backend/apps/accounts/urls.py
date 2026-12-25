from rest_framework.routers import DefaultRouter

from apps.accounts.views import (
    AgentProfileViewSet,
    DepartmentViewSet,
    SkillViewSet,
    TeamViewSet,
    UserViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("teams", TeamViewSet, basename="team")
router.register("agents", AgentProfileViewSet, basename="agent")
router.register("departments", DepartmentViewSet, basename="department")
router.register("skills", SkillViewSet, basename="skill")
urlpatterns = router.urls
