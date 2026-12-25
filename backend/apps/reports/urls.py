from django.urls import path

from apps.reports import views

urlpatterns = [
    path("reports/dashboard/", views.dashboard_view, name="reports-dashboard"),
    path("reports/export/", views.export_view, name="reports-export"),
]
