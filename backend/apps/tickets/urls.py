from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.tickets.views import (
    AttachmentDownloadView,
    CategoryViewSet,
    InboundEmailConfigTestView,
    InboundEmailConfigView,
    InboundEmailListView,
    InboundEmailWebhookView,
    TicketViewSet,
)

router = DefaultRouter()
router.register("tickets", TicketViewSet, basename="ticket")
router.register("categories", CategoryViewSet, basename="category")

urlpatterns = router.urls + [
    path("attachments/<int:pk>/download/", AttachmentDownloadView.as_view(), name="attachment-download"),
    path("inbound/email/", InboundEmailWebhookView.as_view(), name="inbound-email"),
    path("inbound/config/", InboundEmailConfigView.as_view(), name="inbound-email-config"),
    path("inbound/config/test/", InboundEmailConfigTestView.as_view(), name="inbound-email-config-test"),
    path("inbound/emails/", InboundEmailListView.as_view(), name="inbound-email-list"),
]
