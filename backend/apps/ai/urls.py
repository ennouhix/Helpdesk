from django.urls import path

from apps.ai import views

urlpatterns = [
    path("ai/suggest/", views.suggest_view, name="ai-suggest"),
    path("ai/similar/", views.similar_view, name="ai-similar"),
    path("ai/assistant/", views.assistant_view, name="ai-assistant"),
    path("ai/recurring/", views.recurring_view, name="ai-recurring"),
]
