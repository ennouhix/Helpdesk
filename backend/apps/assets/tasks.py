"""Alertes périodiques sur les échéances du parc (licences, garanties)."""
import hashlib
from datetime import timedelta

from celery import shared_task
from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from apps.assets.models import Asset
from apps.notifications.services import notify_many

ASSET_MANAGER_ROLES = ["admin", "itsm_admin", "support_manager"]
ALERT_WINDOW_DAYS = 30
DEDUPE_DAYS = 30


@shared_task
def notify_asset_expirations():
    from apps.accounts.models import User

    today = timezone.localdate()
    horizon = today + timedelta(days=ALERT_WINDOW_DAYS)
    managers = list(User.objects.filter(is_active=True, role__in=ASSET_MANAGER_ROLES))
    sent = 0
    checked = 0
    if not managers:
        return {"checked": 0, "notified": 0}

    def _alert(title, message):
        nonlocal sent
        cache_key = "asset-alert:" + hashlib.sha1(title.encode("utf-8")).hexdigest()
        if not cache.add(cache_key, 1, timeout=DEDUPE_DAYS * 86400):
            return
        notify_many(managers, title, message, kind="asset", link="/actifs")
        sent += 1

    assets = Asset.objects.exclude(status__in=["retired", "lost"]).filter(
        Q(license_expires__isnull=False, license_expires__lte=horizon)
        | Q(warranty_end__isnull=False, warranty_end__lte=horizon)
    )
    for asset in assets:
        checked += 1
        if asset.license_expires and asset.license_expires <= horizon:
            expiry = asset.license_expires
            days = (expiry - today).days
            if days < 0:
                title = f"Licence expirée : {asset.asset_tag} ({expiry.isoformat()})"
                message = f"La licence de {asset.name} ({asset.asset_tag}) a expiré le {expiry.isoformat()} (retard : {-days} j)."
            else:
                title = f"Licence expirant le {expiry.isoformat()} : {asset.asset_tag}"
                message = f"La licence de {asset.name} ({asset.asset_tag}) expire le {expiry.isoformat()} (dans {days} j)."
            _alert(title, message)
        if asset.warranty_end and asset.warranty_end <= horizon:
            expiry = asset.warranty_end
            days = (expiry - today).days
            if days < 0:
                title = f"Garantie expirée : {asset.asset_tag} ({expiry.isoformat()})"
                message = f"La garantie de {asset.name} ({asset.asset_tag}) a expiré le {expiry.isoformat()} (retard : {-days} j)."
            else:
                title = f"Garantie expirant le {expiry.isoformat()} : {asset.asset_tag}"
                message = f"La garantie de {asset.name} ({asset.asset_tag}) expire le {expiry.isoformat()} (dans {days} j)."
            _alert(title, message)
    return {"checked": checked, "notified": sent}
