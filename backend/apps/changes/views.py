from django.db import transaction
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.audit import services as audit
from apps.changes.models import CABMeeting, ChangeApproval, ChangeRequest
from apps.changes.serializers import CABMeetingSerializer, ChangeRequestSerializer
from apps.core.permissions import RBACPermission, user_has_perm
from apps.core.utils import client_ip
from apps.notifications.services import notify, notify_many

FIELD_EDITABLE = [
    "title", "description", "change_type", "risk_level", "risk_analysis", "impact_description",
    "implementation_plan", "rollback_plan", "planned_start", "planned_end", "category", "implementer",
]
REQUIRED_FOR_SUBMIT = ["description", "rollback_plan", "impact_description"]
LOCKED_STATUSES = {"completed", "failed", "cancelled", "rejected"}


class ChangeRequestViewSet(viewsets.ModelViewSet):
    serializer_class = ChangeRequestSerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["change.manage", "change.view", "ticket.view_all"],
        "retrieve": ["change.manage", "change.view", "ticket.view_all"],
        "create": "change.manage",
        "update": "change.manage",
        "partial_update": "change.manage",
        "destroy": "change.manage",
        "submit": "change.manage",
        "decide": ["change.approve", "change.manage"],
        "schedule": "change.manage",
        "start": "change.manage",
        "complete": "change.manage",
        "fail": "change.manage",
        "cancel": "change.manage",
    }
    queryset = ChangeRequest.objects.select_related("requester", "implementer", "category", "cab_meeting").prefetch_related("approvals", "approvals__approver")
    filterset_fields = ["status", "change_type", "risk_level", "requester", "implementer"]
    search_fields = ["number", "title", "description"]
    ordering_fields = ["created_at", "planned_start", "status", "risk_level"]

    def perform_create(self, serializer):
        change = serializer.save(requester=self.request.user)
        audit.log(self.request.user, "change.created", "change", change.number, {"title": change.title}, client_ip(self.request))

    def perform_update(self, serializer):
        change = self.get_object()
        if change.status in LOCKED_STATUSES:
            raise ValidationError({"detail": "Ce changement ne peut plus être modifié."})
        change = serializer.save()
        audit.log(self.request.user, "change.updated", "change", change.number, {}, client_ip(self.request))

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        change = self.get_object()
        if change.status not in ("draft", "assessment"):
            raise ValidationError({"detail": "Seul un changement en brouillon ou en analyse peut être soumis."})
        missing = [f for f in REQUIRED_FOR_SUBMIT if not getattr(change, f)]
        if missing:
            raise ValidationError({"detail": f"Champs requis manquants : {', '.join(missing)}."})
        raw_approver_ids = request.data.get("approver_ids") or []
        if not isinstance(raw_approver_ids, list):
            raise ValidationError({"approver_ids": "Liste d'identifiants attendue."})
        approver_ids = []
        try:
            for raw in raw_approver_ids:
                uid = int(raw)
                if uid not in approver_ids:
                    approver_ids.append(uid)
        except (TypeError, ValueError):
            raise ValidationError({"approver_ids": "Identifiants d'approbateurs invalides."})
        if change.change_type == "standard":
            change.status = "approved"
            change.save(update_fields=["status", "updated_at"])
            return Response(ChangeRequestSerializer(change).data)
        if request.user.id in approver_ids:
            raise ValidationError({"approver_ids": "Le demandeur ne peut pas s'auto-approuver."})
        if approver_ids:
            candidates = list(User.objects.filter(pk__in=approver_ids, is_active=True))
            by_id = {u.pk: u for u in candidates}
            approvers = []
            for uid in approver_ids:
                user = by_id.get(uid)
                if not user or not (user_has_perm(user, "change.approve") or user.role in ("support_manager", "itsm_admin", "admin")):
                    raise ValidationError({"approver_ids": "Un ou plusieurs approbateurs sont invalides, inactifs ou ne peuvent pas approuver."})
                approvers.append(user)
        else:
            # Candidats par défaut : responsables support et administrateurs ITSM, hors demandeur
            approvers = list(
                User.objects.filter(role__in=["support_manager", "itsm_admin", "admin"], is_active=True)
                .exclude(pk=request.user.pk)[:3]
            )
        if not approvers:
            raise ValidationError({"approver_ids": "Aucun approbateur disponible (désignez des approbateurs ou créez un responsable support)."})
        with transaction.atomic():
            change.status = "pending_approval"
            change.save(update_fields=["status", "updated_at"])
            for user in approvers:
                ChangeApproval.objects.get_or_create(change=change, approver=user)
            notify_many(approvers, "Changement à approuver", f"Le changement {change.number} — {change.title} attend votre approbation.", kind="change", link=f"/changements/{change.id}")
        audit.log(request.user, "change.submitted", "change", change.number, {"approvers": [a.email for a in approvers]}, client_ip(request))
        return Response(ChangeRequestSerializer(change).data)

    @action(detail=True, methods=["post"])
    def decide(self, request, pk=None):
        change = self.get_object()
        if change.status != "pending_approval":
            raise ValidationError({"detail": "Ce changement n'est pas en attente d'approbation."})
        approval = change.approvals.filter(approver=request.user).first()
        if not approval:
            if not user_has_perm(request.user, "change.approve"):
                raise PermissionDenied("Vous n'êtes pas approbateur de ce changement.")
            raise ValidationError({"detail": "Vous n'êtes pas désigné comme approbateur de ce changement."})
        if approval.decision != "pending":
            raise ValidationError({"detail": "Vous avez déjà statué sur ce changement."})
        decision = request.data.get("decision")
        if decision not in ("approved", "rejected"):
            raise ValidationError({"decision": "Décision invalide (approved/rejected)."})
        approval.decision = decision
        approval.comment = request.data.get("comment", "")
        approval.decided_at = timezone.now()
        approval.save()
        audit.log(request.user, f"change.{decision}", "change", change.number, {"comment": approval.comment}, client_ip(request))
        if decision == "rejected":
            change.status = "rejected"
            change.save(update_fields=["status", "updated_at"])
            notify(change.requester, "Changement rejeté", f"Le changement {change.number} a été rejeté par {request.user.get_full_name()}.", kind="change", link=f"/changements/{change.id}")
        elif change.approvals.filter(decision="approved").exists():
            change.status = "approved"
            change.save(update_fields=["status", "updated_at"])
            notify(change.requester, "Changement approuvé", f"Le changement {change.number} a été approuvé.", kind="change", link=f"/changements/{change.id}")
        return Response(ChangeRequestSerializer(change).data)

    def _set_status(self, change, new_status, extra_fields=None):
        change.status = new_status
        fields = ["status", "updated_at"]
        for k, v in (extra_fields or {}).items():
            setattr(change, k, v)
            fields.append(k)
        change.save(update_fields=fields)

    @action(detail=True, methods=["post"])
    def schedule(self, request, pk=None):
        change = self.get_object()
        if change.status != "approved":
            raise ValidationError({"detail": "Le changement doit être approuvé avant planification."})
        planned_start = request.data.get("planned_start") or change.planned_start
        planned_end = request.data.get("planned_end") or change.planned_end
        if not planned_start or not planned_end:
            raise ValidationError({"detail": "Dates planifiées requises (planned_start, planned_end)."})
        if str(planned_end) <= str(planned_start):
            raise ValidationError({"detail": "La fin doit être après le début."})
        self._set_status(change, "scheduled", {"planned_start": planned_start, "planned_end": planned_end})
        audit.log(request.user, "change.scheduled", "change", change.number, {"start": str(planned_start)}, client_ip(request))
        return Response(ChangeRequestSerializer(change).data)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        change = self.get_object()
        if change.status not in ("approved", "scheduled"):
            raise ValidationError({"detail": "Le changement doit être approuvé ou planifié."})
        self._set_status(change, "in_progress", {"actual_start": timezone.now()})
        return Response(ChangeRequestSerializer(change).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        change = self.get_object()
        if change.status != "in_progress":
            raise ValidationError({"detail": "Le changement n'est pas en cours d'exécution."})
        self._set_status(change, "completed", {"actual_end": timezone.now()})
        if request.data.get("completion_notes"):
            change.implementation_plan = (change.implementation_plan + "\n\n--- Compte rendu ---\n" + request.data["completion_notes"]).strip()
            change.save(update_fields=["implementation_plan"])
        notify(change.requester, "Changement terminé", f"Le changement {change.number} est terminé.", kind="change", link=f"/changements/{change.id}")
        audit.log(request.user, "change.completed", "change", change.number, {}, client_ip(request))
        return Response(ChangeRequestSerializer(change).data)

    @action(detail=True, methods=["post"])
    def fail(self, request, pk=None):
        change = self.get_object()
        if change.status not in ("in_progress", "scheduled"):
            raise ValidationError({"detail": "Statut incompatible."})
        self._set_status(change, "failed", {"actual_end": timezone.now()})
        notify(change.requester, "Changement échoué", f"Le changement {change.number} a échoué. Consultez le plan de retour arrière.", kind="change", link=f"/changements/{change.id}")
        return Response(ChangeRequestSerializer(change).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        change = self.get_object()
        if change.status in LOCKED_STATUSES or change.status == "in_progress":
            raise ValidationError({"detail": "Ce changement ne peut plus être annulé."})
        self._set_status(change, "cancelled")
        audit.log(request.user, "change.cancelled", "change", change.number, {}, client_ip(request))
        return Response(ChangeRequestSerializer(change).data)


class CABMeetingViewSet(viewsets.ModelViewSet):
    serializer_class = CABMeetingSerializer
    permission_classes = [RBACPermission]
    perm_map = {
        "list": ["change.manage", "change.view"],
        "retrieve": ["change.manage", "change.view"],
        "create": "cab.manage",
        "update": "cab.manage",
        "partial_update": "cab.manage",
        "destroy": "cab.manage",
    }
    queryset = CABMeeting.objects.prefetch_related("changes").all()

    def perform_create(self, serializer):
        meeting = serializer.save(created_by=self.request.user)
        audit.log(self.request.user, "cab.created", "cab", meeting.pk, {"title": meeting.title}, client_ip(self.request))
