"""Utilitaires partagés : numérotation atomique, helpers."""
from django.db import transaction
from django.utils import timezone


def next_number(model, field, prefix, width=6):
    """Génère un numéro séquentiel `PREFIX-000001`. À appeler dans une transaction."""
    last = (
        model.objects.select_for_update()
        .filter(**{f"{field}__startswith": f"{prefix}-"})
        .order_by(f"-{field}")
        .values_list(field, flat=True)
        .first()
    )
    seq = 0
    if last:
        try:
            seq = int(last.split("-")[-1])
        except ValueError:
            seq = 0
    return f"{prefix}-{str(seq + 1).zfill(width)}"


def client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def now():
    return timezone.now()
