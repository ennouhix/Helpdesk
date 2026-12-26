import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


@shared_task
def send_email_task(subject, message, recipient_list):
    if not recipient_list:
        return 0
    try:
        sent = send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, recipient_list, fail_silently=False)
    except Exception as exc:
        logger.warning("Échec d'envoi d'email « %s » à %s : %s", subject[:80], recipient_list, exc)
        return 0
    return sent if isinstance(sent, int) else len(recipient_list)
