"""RBAC : rôles, codes de permission, permission DRF basée sur une table rôle→permissions."""
from rest_framework.permissions import BasePermission

# Matrice rôle -> codes de permission. "*" = toutes les permissions.
ADMIN = "admin"
ITSM_ADMIN = "itsm_admin"
SUPPORT_MANAGER = "support_manager"
AGENT_L1 = "agent_l1"
AGENT_L2 = "agent_l2"
AGENT_L3 = "agent_l3"
REQUESTER = "requester"
AUDITOR = "auditor"

ROLE_CHOICES = [
    (ADMIN, "Super Administrateur"),
    (ITSM_ADMIN, "Administrateur ITSM"),
    (SUPPORT_MANAGER, "Responsable Support"),
    (AGENT_L1, "Agent Support N1"),
    (AGENT_L2, "Agent Support N2"),
    (AGENT_L3, "Agent Support N3"),
    (REQUESTER, "Demandeur / Collaborateur"),
    (AUDITOR, "Auditeur"),
]

AGENT_ROLES = {ADMIN, ITSM_ADMIN, SUPPORT_MANAGER, AGENT_L1, AGENT_L2, AGENT_L3, AUDITOR}
ALL_ROLES = {choice[0] for choice in ROLE_CHOICES}

_AGENT_TICKET_PERMS = {
    "ticket.view_all", "ticket.create", "ticket.edit", "ticket.assign", "ticket.merge",
    "ticket.comment", "ticket.transition", "ticket.attach", "ticket.use_ai", "kb.view",
    "asset.view", "notification.use", "report.view", "catalog.view",
}

ROLE_PERMISSIONS = {
    ADMIN: {"*"},
    ITSM_ADMIN: {
        "ticket.view_all", "ticket.create", "ticket.edit", "ticket.assign", "ticket.merge",
        "ticket.comment", "ticket.transition", "ticket.attach", "ticket.close", "ticket.delete",
        "ticket.use_ai", "problem.manage", "change.manage", "change.approve", "kb.view", "kb.manage",
        "asset.view", "asset.manage", "sla.manage", "team.manage", "user.manage", "category.manage",
        "report.view", "audit.view", "ai.use", "settings.manage", "notification.use",
        "calendar.manage", "cab.manage", "asset.assign",
        "catalog.view", "catalog.manage", "service.approve",
    },
    SUPPORT_MANAGER: {
        "ticket.view_all", "ticket.create", "ticket.edit", "ticket.assign", "ticket.merge",
        "ticket.comment", "ticket.transition", "ticket.attach", "ticket.close", "ticket.use_ai",
        "problem.manage", "change.manage", "change.approve", "kb.view", "kb.manage",
        "asset.view", "asset.manage", "asset.assign", "team.manage", "agent.manage",
        "report.view", "audit.view", "ai.use", "notification.use", "settings.manage",
        "calendar.manage", "cab.manage", "category.manage",
        "catalog.view", "catalog.manage", "service.approve",
    },
    AGENT_L1: _AGENT_TICKET_PERMS | {"agent.manage"},
    AGENT_L2: _AGENT_TICKET_PERMS | {"problem.manage", "kb.manage", "change.manage", "asset.manage", "asset.assign", "calendar.manage"},
    AGENT_L3: _AGENT_TICKET_PERMS | {"problem.manage", "kb.manage", "change.manage", "change.approve", "asset.manage", "asset.assign", "calendar.manage", "cab.manage"},
    REQUESTER: {
        "ticket.view_own", "ticket.create", "ticket.comment", "ticket.attach", "ticket.reopen",
        "ticket.rate", "kb.view", "notification.use", "portal.use", "catalog.view",
    },
    AUDITOR: {
        "ticket.view_all", "kb.view", "asset.view", "report.view", "audit.view", "notification.use",
        "change.view", "problem.view", "catalog.view",
    },
}


def permissions_for(role: str) -> set:
    return ROLE_PERMISSIONS.get(role, set())


def user_has_perm(user, code: str) -> bool:
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if user.is_superuser and user.role == ADMIN:
        return True
    perms = permissions_for(user.role)
    return "*" in perms or code in perms


class RBACPermission(BasePermission):
    """Permission DRF : lit `view.perm_map` (action -> code) et `view.required_perms`."""

    message = "Vous n'avez pas la permission d'effectuer cette action."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        perm_map = getattr(view, "perm_map", {}) or {}
        code = perm_map.get(getattr(view, "action", None))
        if code is None:
            code = getattr(view, "required_perm", None)
        if code is None:
            return True
        codes = code if isinstance(code, (list, tuple, set)) else [code]
        return any(user_has_perm(user, c) for c in codes)


class PermMixin:
    """Raccourci : `permission_classes = [RBACPermission]` et `perm_map` sur chaque ViewSet."""

    permission_classes = [RBACPermission]
