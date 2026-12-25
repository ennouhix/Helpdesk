from apps.notifications.models import Notification
from apps.notifications.tasks import send_email_task


def notify(user, title, message, kind="info", link="", email=True):
    if not user or not getattr(user, "is_active", False):
        return None
    notif = Notification.objects.create(
        user=user, title=title[:180], message=message, kind=kind, link=link[:200]
    )
    if email and getattr(user, "email", ""):
        try:
            send_email_task.delay(title, message + (f"\n\nLien : {link}" if link else ""), [user.email])
        except Exception:
            pass
    return notif


def notify_many(users, title, message, kind="info", link=""):
    seen = set()
    for user in users:
        if user and user.pk not in seen:
            seen.add(user.pk)
            notify(user, title, message, kind=kind, link=link)
