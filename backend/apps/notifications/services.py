import logging

from django.conf import settings

from apps.notifications.models import Notification, NotificationPreference
from apps.notifications.tasks import send_email_task

logger = logging.getLogger(__name__)


def notify(user, title, message, kind="info", link="", email=True):
    if not user or not getattr(user, "is_active", False):
        return None
    pref = NotificationPreference.objects.filter(user=user).first()
    if pref and kind in (pref.muted_kinds or []):
        return None
    in_app = pref.in_app_enabled if pref else True
    email_allowed = (pref.email_enabled if pref else True) and email
    notif = None
    if in_app:
        notif = Notification.objects.create(
            user=user, title=title[:180], message=message, kind=kind, link=link[:200]
        )
    if email_allowed and getattr(user, "email", ""):
        email_message = message
        if link:
            if link.startswith(("http://", "https://")):
                full_link = link
            else:
                full_link = f"{settings.FRONTEND_URL.rstrip('/')}/{link.lstrip('/')}"
            email_message = f"{message}\n\nOuvrir le ticket : {full_link}"
        try:
            send_email_task.delay(title, email_message, [user.email])
        except Exception as exc:  # la notification in-app reste créée même si la file email échoue
            logger.warning("Échec de mise en file de l'email de notification pour %s : %s", user.email, exc)
    return notif


def notify_many(users, title, message, kind="info", link=""):
    seen = set()
    for user in users:
        if user and user.pk not in seen:
            seen.add(user.pk)
            notify(user, title, message, kind=kind, link=link)
