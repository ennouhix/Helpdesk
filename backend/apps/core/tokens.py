"""Accès paresseux aux fonctions de permission (évite les imports circulaires)."""
from apps.core.permissions import permissions_for, user_has_perm

__all__ = ["permissions_for", "user_has_perm", "has_perm"]


def has_perm(user, code: str) -> bool:
    return user_has_perm(user, code)
