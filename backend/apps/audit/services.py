from apps.audit.models import AuditLog


def log(user, action, entity_type="", entity_id="", detail=None, ip=None):
    try:
        AuditLog.objects.create(
            user=user if (user and getattr(user, "is_authenticated", False)) else None,
            action=action,
            entity_type=str(entity_type or ""),
            entity_id=str(entity_id or ""),
            detail=detail or {},
            ip=ip,
        )
    except Exception:  # l'audit ne doit jamais bloquer une action métier
        pass
