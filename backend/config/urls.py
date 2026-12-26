from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.core.views import global_search, health

api_v1 = [
    path("health/", health, name="health"),
    path("search/", global_search, name="global-search"),
    path("auth/", include("apps.accounts.urls_auth")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.tickets.urls")),
    path("", include("apps.catalog.urls")),
    path("", include("apps.sla.urls")),
    path("", include("apps.problems.urls")),
    path("", include("apps.changes.urls")),
    path("", include("apps.knowledge.urls")),
    path("", include("apps.assets.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.audit.urls")),
    path("", include("apps.ai.urls")),
    path("", include("apps.reports.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
