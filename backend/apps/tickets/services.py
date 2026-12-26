"""Services métier des tickets : création, transitions, affectation, commentaires, fusion."""
from django.db import transaction
from django.utils import timezone

from apps.audit import services as audit
from apps.notifications.services import notify, notify_many
from apps.sla import services as sla
from apps.tickets.models import (
    CSAT,
    Ticket,
    TicketComment,
    TicketHistory,
    TicketRelation,
)

VALID_TRANSITIONS = {
    "new": {"qualification", "open", "in_progress", "pending", "resolved", "closed"},
    "qualification": {"assigned", "open", "in_progress", "pending", "resolved", "closed"},
    "open": {"qualification", "assigned", "in_progress", "pending", "resolved", "closed"},
    "assigned": {"qualification", "open", "in_progress", "pending", "resolved", "closed"},
    "in_progress": {"pending", "resolved", "closed", "open", "assigned"},
    "pending": {"in_progress", "open", "assigned", "resolved", "closed"},
    "resolved": {"closed", "open"},
    "closed": {"open"},
}
REOPEN_STATUSES = {"resolved", "closed"}
OPEN_STATUSES = ["new", "qualification", "open", "assigned", "in_progress", "pending"]
CRITICALITY_BY_PRIORITY = {"low": "low", "normal": "normal", "high": "high", "critical": "critical"}
RESOLVED_STATUSES = ["resolved", "closed"]
UNSET = object()


def normalize_tags(tags):
    """Normalise les tags : liste de chaînes courtes, sans doublon ni vide (max 15)."""
    from rest_framework.exceptions import ValidationError

    if tags in (None, ""):
        return []
    if not isinstance(tags, (list, tuple)):
        raise ValidationError({"tags": "Liste attendue."})
    out, seen = [], set()
    for raw in tags:
        if not isinstance(raw, str):
            raise ValidationError({"tags": "Chaque tag doit être une chaîne de caractères."})
        tag = raw.strip()[:40]
        if not tag or tag.lower() in seen:
            continue
        seen.add(tag.lower())
        out.append(tag)
        if len(out) >= 15:
            break
    return out


def maybe_escalate_on_update(ticket, actor, old_priority="", ip=None):
    """Auto-escalade lorsqu'un incident devient critique ou qu'un incident est déclaré majeur."""
    if ticket.type != "incident" or ticket.resolved_at or ticket.status in ("closed",):
        return False
    if ticket.is_major:
        return False
    if ticket.priority == "critical":
        reason = "Incident critique" if old_priority != "critical" else "Incident critique"
        return escalate_ticket(ticket, actor, reason, ip=ip, auto=True)
    return False


def priority_from_urgency_impact(urgency, impact):
    """Matrice de priorité ITIL simplifiée (urgence x impact)."""
    if urgency == "high" and impact == "high":
        return "critical"
    if "high" in (urgency, impact):
        return "high"
    if urgency == "low" and impact == "low":
        return "low"
    return "normal"


def criticality_for_priority(priority):
    return CRITICALITY_BY_PRIORITY.get(priority, "normal")


def escalate_ticket(ticket, actor=None, reason="", ip=None, auto=False):
    """Escalade un incident : marque incident majeur, notifie l'encadrement et les responsables d'équipe.

    Idempotent : une seule escalade automatique par ticket (sauf `force=True` non exposé).
    """
    if ticket.is_major:
        return False
    ticket.is_major = True
    ticket.criticality = "critical"
    ticket.save(update_fields=["is_major", "criticality", "updated_at"])

    from apps.accounts.models import User

    recipients = []
    if ticket.team_id:
        recipients.extend([m.user for m in ticket.team.memberships.filter(is_lead=True).select_related("user")])
    recipients.extend(
        User.objects.filter(
            is_active=True, role__in=["support_manager", "itsm_admin", "admin"]
        )
    )
    if ticket.assignee:
        recipients.append(ticket.assignee)
    label = "Escalade automatique" if auto else "Escalade"
    detail = reason or "Incident majeur"
    add_history(ticket, actor, "escalated", "is_major", "", f"{label} : {detail}")
    notify_many(
        recipients,
        f"{label} — {ticket.number}",
        f"Le ticket {ticket.number} « {ticket.title} » a été escaladé ({detail}).",
        kind="sla" if auto else "ticket",
        link=f"/tickets/{ticket.id}",
    )
    audit.log(actor, "ticket.escalated", "ticket", ticket.number, {"reason": detail, "auto": auto}, ip)
    return True


def add_history(ticket, actor, action, field="", old="", new=""):
    return TicketHistory.objects.create(
        ticket=ticket, actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action, field=field, old_value=str(old or ""), new_value=str(new or ""),
    )


def _team_for_category(category):
    if not category:
        return None
    if category.default_team_id:
        return category.default_team
    if category.parent_id and category.parent.default_team_id:
        return category.parent.default_team
    return None


def pick_agent(team):
    """Agent disponible le moins chargé de l'équipe (charge < max)."""
    from django.db.models import Count, Q

    from apps.accounts.models import AgentProfile

    profiles = (
        AgentProfile.objects.filter(
            user__is_active=True, availability="available", user__team_memberships__team=team
        )
        .select_related("user")
        .annotate(
            load=Count(
                "user__assigned_tickets",
                filter=Q(user__assigned_tickets__status__in=OPEN_STATUSES),
                distinct=True,
            )
        )
    )
    best, best_load = None, None
    for profile in profiles:
        if profile.load >= profile.max_open_tickets:
            continue
        if best_load is None or profile.load < best_load:
            best, best_load = profile.user, profile.load
    return best


def auto_assign(ticket, actor=None):
    """Affecte automatiquement : équipe de la catégorie puis agent le moins chargé."""
    changed = False
    if not ticket.team_id:
        team = _team_for_category(ticket.category)
        if team:
            ticket.team = team
            changed = True
    if ticket.team_id and not ticket.assignee_id:
        agent = pick_agent(ticket.team)
        if agent:
            ticket.assignee = agent
            changed = True
    if changed:
        ticket.save(update_fields=["team", "assignee", "updated_at"])
        add_history(ticket, actor, "auto_assigned", "assignee", "", ticket.assignee.email if ticket.assignee else (ticket.team.name if ticket.team else ""))
        if ticket.assignee:
            notify(ticket.assignee, "Nouveau ticket affecté", f"Le ticket {ticket.number} — {ticket.title} vous a été affecté.", kind="assignment", link=f"/tickets/{ticket.id}")
    return changed


@transaction.atomic
def create_ticket(*, requester, title, description, type="incident", category=None, subcategory=None,
                  priority="normal", urgency="normal", impact="normal", criticality=None, team=None, assignee=None,
                  service=None, service_data=None,
                  source="portal", assets=None, tags=None, created_at=None, auto_assign_flag=False, actor=None, ip=None):
    from rest_framework.exceptions import ValidationError

    if subcategory:
        if subcategory.parent_id is None:
            raise ValidationError({"subcategory": "La sous-catégorie doit appartenir à une catégorie parente."})
        if category and subcategory.parent_id != category.pk:
            raise ValidationError({"subcategory": "La sous-catégorie n'appartient pas à la catégorie choisie."})
        if not category:
            category = subcategory.parent
    ticket = Ticket(
        title=title.strip(),
        description=description.strip(),
        type=type,
        category=category,
        subcategory=subcategory,
        priority=priority,
        urgency=urgency,
        impact=impact,
        criticality=criticality or criticality_for_priority(priority),
        requester=requester,
        team=team or _team_for_category(category),
        assignee=assignee,
        service=service,
        service_data=service_data or {},
        approval_status="pending" if (service and service.requires_approval) else "none",
        source=source,
        tags=normalize_tags(tags),
        created_at=created_at or timezone.now(),
    )
    pending_approval = ticket.approval_status == "pending"
    ticket.save()
    if assets:
        ticket.assets.set(assets)
    sla.apply_sla(ticket, now=ticket.created_at)
    ticket.save()
    add_history(ticket, actor or requester, "created", "status", "", ticket.status)
    if ticket.sla_policy_id:
        add_history(ticket, actor or requester, "sla_applied", "sla_policy", "", f"{ticket.sla_policy.name} (réponse {ticket.response_due_at:%d/%m %H:%M}, résolution {ticket.resolution_due_at:%d/%m %H:%M})")
    if pending_approval:
        add_history(ticket, actor or requester, "approval_requested", "approval_status", "", "pending")
    elif auto_assign_flag and not ticket.assignee_id:
        auto_assign(ticket, actor or requester)
    elif ticket.assignee_id and not pending_approval:
        notify(ticket.assignee, "Nouveau ticket affecté", f"Le ticket {ticket.number} — {ticket.title} vous a été affecté.", kind="assignment", link=f"/tickets/{ticket.id}")
    if not pending_approval and ticket.team_id and not ticket.assignee_id:
        leads = [m.user for m in ticket.team.memberships.filter(is_lead=True).select_related("user")]
        notify_many(leads, "Nouveau ticket dans votre équipe", f"Le ticket {ticket.number} — {ticket.title} attend une affectation.", kind="ticket", link=f"/tickets/{ticket.id}")
    if pending_approval:
        from apps.accounts.models import User

        approvers = list(
            User.objects.filter(is_active=True, role__in=["support_manager", "itsm_admin", "admin"])
        )
        notify_many(
            approvers,
            "Demande de service à approuver",
            f"La demande {ticket.number} « {ticket.title} » ({service.name}) attend votre validation.",
            kind="approval",
            link=f"/tickets/{ticket.id}",
        )
        if actor and actor != requester:
            notify(
                requester,
                "Demande en attente d'approbation",
                f"Votre demande {ticket.number} « {ticket.title} » a été enregistrée et attend une validation.",
                kind="approval",
                link=f"/tickets/{ticket.id}",
            )
    audit.log(actor or requester, "ticket.created", "ticket", ticket.number, {"title": ticket.title, "type": ticket.type}, ip)
    if ticket.type == "incident" and ticket.priority == "critical":
        escalate_ticket(ticket, actor or requester, "Incident critique déclaré", ip=ip, auto=True)
    return ticket


def transition(ticket, new_status, actor, note="", ip=None):
    """Change le statut d'un ticket en respectant le workflow ITIL."""
    from rest_framework.exceptions import ValidationError

    old = ticket.status
    if new_status not in dict(Ticket.STATUS_CHOICES):
        raise ValidationError({"status": "Statut invalide."})
    if new_status == old:
        raise ValidationError({"status": "Le ticket est déjà dans ce statut."})
    if new_status not in VALID_TRANSITIONS.get(old, set()):
        raise ValidationError({"status": f"Transition {old} → {new_status} non autorisée."})
    if ticket.approval_status == "pending" and new_status in ("in_progress", "pending", "resolved", "closed"):
        raise ValidationError({"status": "Cette demande de service est en attente d'approbation."})

    now = timezone.now()
    was_paused = bool(ticket.sla_paused_at)
    is_reopen = old in REOPEN_STATUSES and new_status == "open"
    is_resolution = new_status in ("resolved", "closed")

    # Un ticket en pause qui est résolu/fermé doit d'abord reprendre son SLA :
    # l'échéance est décalée du temps restant avant de contrôler le dépassement.
    resumed_on_resolution = was_paused and is_resolution and not is_reopen
    if resumed_on_resolution:
        sla.resume_sla(ticket, now)
        add_history(ticket, actor, "sla_resumed", "status", "", new_status)
        was_paused = False

    if new_status == "resolved":
        ticket.resolved_at = now
    elif new_status == "closed":
        ticket.closed_at = now
        if not ticket.resolved_at:
            ticket.resolved_at = now
    if is_resolution and ticket.resolution_due_at and now > ticket.resolution_due_at and not was_paused:
        ticket.resolution_breached = True

    if is_reopen:
        ticket.reopened_count += 1
        ticket.resolved_at = None
        ticket.closed_at = None
        # La réouverture redémarre intégralement le délai de résolution.
        if ticket.sla_policy:
            cal = ticket.sla_policy.calendar or sla.default_calendar()
            ticket.resolution_due_at = sla.add_business_seconds(
                now, ticket.sla_policy.resolution_minutes * 60, cal
            )
            ticket.resolution_breached = False
            ticket.sla_alerted = False
            ticket.sla_paused_at = None
    ticket.status = new_status

    # Pause / reprise SLA pour les autres transitions
    policy = ticket.sla_policy
    if policy and not is_reopen and not resumed_on_resolution and not is_resolution:
        pause_statuses = policy.pause_statuses or []
        if new_status in pause_statuses and not was_paused:
            sla.pause_sla(ticket, now)
            add_history(ticket, actor, "sla_paused", "status", "", new_status)
        elif was_paused and new_status not in pause_statuses:
            sla.resume_sla(ticket, now)
            add_history(ticket, actor, "sla_resumed", "status", "", new_status)

    ticket.save()
    add_history(ticket, actor, "reopened" if is_reopen else "status_changed", "status", old, new_status)
    if is_reopen and ticket.sla_policy_id:
        # Trace du nouveau délai SLA après réouverture
        add_history(ticket, actor, "sla_recalculated", "sla_policy", "", ticket.sla_policy.name)
    if note:
        TicketComment.objects.create(ticket=ticket, author=actor, body=note, is_internal=True)

    link = f"/tickets/{ticket.id}"
    if new_status in ("resolved", "closed") and actor != ticket.requester:
        notify(ticket.requester, f"Ticket {ticket.number} {'résolu' if new_status == 'resolved' else 'fermé'}",
               f"Votre ticket « {ticket.title} » est {dict(Ticket.STATUS_CHOICES)[new_status].lower()}.", kind="resolution", link=link)
    else:
        notify(ticket.requester, "Mise à jour de votre ticket",
               f"Le statut du ticket {ticket.number} est passé à « {dict(Ticket.STATUS_CHOICES)[new_status]} ».", kind="status", link=link)
    if ticket.assignee and ticket.assignee != actor and new_status not in ("resolved", "closed"):
        notify(ticket.assignee, "Statut modifié", f"Le ticket {ticket.number} est passé à « {dict(Ticket.STATUS_CHOICES)[new_status]} » par {actor.get_full_name() if actor else 'système'}.", kind="status", link=link)
    audit.log(actor, "ticket.status_changed", "ticket", ticket.number, {"from": old, "to": new_status}, ip)
    if ticket.type == "incident" and ticket.priority == "critical":
        escalate_ticket(ticket, actor, "Incident critique en cours de traitement", ip=ip, auto=True)
    return ticket


def assign(ticket, assignee=UNSET, team=UNSET, actor=None, ip=None):
    """Affecte ou désaffecte un ticket.

    `UNSET` = champ non fourni (inchangé) ; `None` = désaffectation explicite.
    """
    changes = []
    team_explicitly_cleared = False
    if team is not UNSET and team != ticket.team:
        old_team = ticket.team.name if ticket.team else ""
        ticket.team = team
        team_explicitly_cleared = team is None
        changes.append(("team", old_team, team.name if team else ""))
    if assignee is not UNSET and assignee != ticket.assignee:
        old = ticket.assignee.email if ticket.assignee else ""
        old_assignee = ticket.assignee
        ticket.assignee = assignee
        changes.append(("assignee", old, assignee.email if assignee else ""))
    if not changes:
        return ticket

    # Si on affecte un agent sans préciser d'équipe et que le ticket n'a pas d'équipe,
    # rattacher la première équipe de l'agent (sauf si l'équipe a été explicitement retirée).
    active_assignee = ticket.assignee if assignee is not UNSET else None
    if active_assignee and not ticket.team_id and not team_explicitly_cleared:
        membership = active_assignee.team_memberships.select_related("team").first()
        if membership:
            ticket.team = membership.team
            changes.append(("team", "", membership.team.name))

    if ticket.assignee and not ticket.first_response_at:
        if ticket.status == "new":
            ticket.status = "open"
            add_history(ticket, actor, "status_changed", "status", "new", "open")
        elif ticket.status in ("qualification", "open"):
            old_status = ticket.status
            ticket.status = "assigned"
            add_history(ticket, actor, "status_changed", "status", old_status, "assigned")
    elif not ticket.assignee and ticket.status == "assigned":
        ticket.status = "open"
        add_history(ticket, actor, "status_changed", "status", "assigned", "open")
    ticket.save()
    for field, old, new in changes:
        add_history(ticket, actor, "assigned" if field == "assignee" else "team_changed", field, old, new)
    assignee_changed = any(c[0] == "assignee" for c in changes)
    if ticket.assignee and assignee_changed:
        notify(ticket.assignee, "Ticket affecté", f"Le ticket {ticket.number} — {ticket.title} vous a été affecté.", kind="assignment", link=f"/tickets/{ticket.id}")
    audit.log(actor, "ticket.assigned", "ticket", ticket.number, {f[0]: f[2] for f in changes}, ip)
    return ticket


def approve_service_request(ticket, actor, note="", ip=None):
    """Approuve une demande de service en attente de validation."""
    from rest_framework.exceptions import ValidationError

    if ticket.approval_status != "pending":
        raise ValidationError({"detail": "Cette demande n'est pas en attente d'approbation."})
    now = timezone.now()
    ticket.approval_status = "approved"
    ticket.approval_note = (note or "").strip()
    ticket.approved_by = actor
    ticket.approved_at = now
    ticket.save(update_fields=["approval_status", "approval_note", "approved_by", "approved_at", "updated_at"])
    add_history(ticket, actor, "service_approved", "approval_status", "pending", "approved")
    if ticket.approval_note:
        TicketComment.objects.create(ticket=ticket, author=actor, body=f"Demande approuvée : {ticket.approval_note}", is_internal=True)
    link = f"/tickets/{ticket.id}"
    notify(
        ticket.requester,
        "Demande de service approuvée",
        f"Votre demande {ticket.number} « {ticket.title} » a été approuvée.",
        kind="approval",
        link=link,
    )
    leads = []
    if ticket.team_id:
        leads = [m.user for m in ticket.team.memberships.filter(is_lead=True).select_related("user")]
    if leads:
        notify_many(
            leads,
            "Demande de service approuvée à traiter",
            f"La demande {ticket.number} « {ticket.title} » est approuvée et peut être prise en charge.",
            kind="assignment",
            link=link,
        )
    audit.log(actor, "ticket.service_approved", "ticket", ticket.number, {"note": ticket.approval_note}, ip)
    return ticket


def reject_service_request(ticket, actor, note="", ip=None):
    """Refuse une demande de service en attente de validation (motif obligatoire) et clôture le ticket."""
    from rest_framework.exceptions import ValidationError

    if ticket.approval_status != "pending":
        raise ValidationError({"detail": "Cette demande n'est pas en attente d'approbation."})
    note = (note or "").strip()
    if not note:
        raise ValidationError({"note": "Indiquez le motif du refus."})
    now = timezone.now()
    ticket.approval_status = "rejected"
    ticket.approval_note = note
    ticket.approved_by = actor
    ticket.approved_at = now
    ticket.status = "closed"
    ticket.resolved_at = ticket.resolved_at or now
    ticket.closed_at = now
    ticket.save(update_fields=[
        "approval_status", "approval_note", "approved_by", "approved_at",
        "status", "resolved_at", "closed_at", "updated_at",
    ])
    add_history(ticket, actor, "service_rejected", "approval_status", "pending", "rejected")
    add_history(ticket, actor, "status_changed", "status", "new", "closed")
    TicketComment.objects.create(ticket=ticket, author=actor, body=f"Demande refusée : {note}", is_internal=True)
    notify(
        ticket.requester,
        "Demande de service refusée",
        f"Votre demande {ticket.number} « {ticket.title} » a été refusée. Motif : {note}",
        kind="approval",
        link=f"/tickets/{ticket.id}",
    )
    audit.log(actor, "ticket.service_rejected", "ticket", ticket.number, {"note": note}, ip)
    return ticket


def transfer_ticket(ticket, new_assignee, actor, note="", ip=None):
    """Transfère un ticket vers un autre technicien (journalisé et notifié)."""
    from rest_framework.exceptions import ValidationError

    if new_assignee.role in ("requester", "auditor"):
        raise ValidationError({"assignee_id": "Cet utilisateur ne peut pas être affecté à un ticket."})
    old_assignee = ticket.assignee
    if old_assignee and old_assignee.pk == new_assignee.pk:
        raise ValidationError({"assignee_id": "Le ticket est déjà affecté à cet agent."})
    ticket.assignee = new_assignee
    old_status = ticket.status
    if old_status in ("new", "qualification", "open", "assigned"):
        ticket.status = "assigned"
    if not ticket.team_id:
        membership = new_assignee.team_memberships.select_related("team").first()
        if membership:
            ticket.team = membership.team
    ticket.save()
    add_history(ticket, actor, "transferred", "assignee", old_assignee.email if old_assignee else "", new_assignee.email)
    if old_status != ticket.status:
        add_history(ticket, actor, "status_changed", "status", old_status, ticket.status)
    if note:
        TicketComment.objects.create(ticket=ticket, author=actor, body=note, is_internal=True)
    link = f"/tickets/{ticket.id}"
    if old_assignee:
        notify(old_assignee, "Ticket transféré", f"Le ticket {ticket.number} a été transféré à {new_assignee.get_full_name()}.", kind="assignment", link=link)
    notify(new_assignee, "Ticket transféré", f"Le ticket {ticket.number} — {ticket.title} vous a été transféré par {actor.get_full_name() if actor else 'le système'}.", kind="assignment", link=link)
    audit.log(actor, "ticket.transferred", "ticket", ticket.number, {"from": old_assignee.email if old_assignee else "", "to": new_assignee.email}, ip)
    return ticket


def add_comment(ticket, author, body, is_internal=False):
    from rest_framework.exceptions import ValidationError

    body = (body or "").strip()
    if not body:
        raise ValidationError({"body": "Le commentaire ne peut pas être vide."})
    if is_internal and author.role == "requester":
        raise ValidationError({"is_internal": "Un demandeur ne peut pas créer de note interne."})
    comment = TicketComment.objects.create(ticket=ticket, author=author, body=body, is_internal=is_internal)
    now = timezone.now()
    link = f"/tickets/{ticket.id}"
    is_agent_public = (not is_internal) and author.role != "requester"
    if is_agent_public and not ticket.first_response_at:
        ticket.first_response_at = now
        if ticket.response_due_at and now > ticket.response_due_at:
            ticket.response_breached = True
        ticket.save(update_fields=["first_response_at", "response_breached", "updated_at"])
        add_history(ticket, author, "first_response", "first_response_at", "", now.isoformat())
    if is_agent_public:
        if ticket.requester != author:
            notify(ticket.requester, "Nouvelle réponse à votre ticket", f"Nouveau commentaire de {author.get_full_name()} sur le ticket {ticket.number}.", kind="comment", link=link)
    else:
        targets = []
        if ticket.assignee and ticket.assignee != author:
            targets.append(ticket.assignee)
        if not ticket.assignee and ticket.team_id:
            targets.extend([m.user for m in ticket.team.memberships.filter(is_lead=True).select_related("user")])
        notify_many(targets, "Nouveau commentaire" if not is_internal else "Nouvelle note interne",
                    f"{author.get_full_name()} a commenté le ticket {ticket.number}.", kind="comment", link=link)
    add_history(ticket, author, "commented", "comment", "", "note interne" if is_internal else "commentaire public")
    Ticket.objects.filter(pk=ticket.pk).update(updated_at=now)
    return comment


def merge_tickets(source, target, actor, ip=None):
    from rest_framework.exceptions import ValidationError

    if source.pk == target.pk:
        raise ValidationError({"target": "Impossible de fusionner un ticket avec lui-même."})
    if target.merged_into_id:
        raise ValidationError({"target": "Le ticket cible est déjà fusionné."})
    if source.merged_into_id:
        raise ValidationError({"detail": "Ce ticket est déjà fusionné dans un autre ticket."})
    source.comments.update(ticket=target)
    source.attachments.update(ticket=target)
    add_history(target, actor, "merged_from", "merged", "", source.number)
    add_history(source, actor, "merged_into", "merged_into", "", target.number)
    source.merged_into = target
    source.status = "closed"
    source.closed_at = timezone.now()
    source.save(update_fields=["merged_into", "status", "closed_at", "updated_at"])
    notify(target.requester, "Tickets fusionnés", f"Votre ticket {source.number} a été fusionné dans le ticket {target.number}.", kind="ticket", link=f"/tickets/{target.id}")
    audit.log(actor, "ticket.merged", "ticket", source.number, {"target": target.number}, ip)
    return source


def add_relation(from_ticket, to_ticket, relation_type, actor):
    from rest_framework.exceptions import ValidationError

    if from_ticket.pk == to_ticket.pk:
        raise ValidationError({"to_ticket": "Un ticket ne peut pas être lié à lui-même."})
    if relation_type not in dict(TicketRelation.RELATION_CHOICES):
        raise ValidationError({"relation_type": "Type de relation invalide."})
    relation, created = TicketRelation.objects.get_or_create(
        from_ticket=from_ticket, to_ticket=to_ticket, relation_type=relation_type,
        defaults={"created_by": actor},
    )
    if created:
        add_history(from_ticket, actor, "related", "relation", "", f"{relation_type} → {to_ticket.number}")
        add_history(to_ticket, actor, "related_by", "relation", "", f"{from_ticket.number} ({relation_type})")
    return relation


def rate_ticket(ticket, user, score, comment=""):
    from rest_framework.exceptions import ValidationError

    if ticket.status not in ("resolved", "closed"):
        raise ValidationError({"detail": "Vous pouvez évaluer le support après la résolution du ticket."})
    if not isinstance(score, int) or score < 1 or score > 5:
        raise ValidationError({"score": "La note doit être comprise entre 1 et 5."})
    if CSAT.objects.filter(ticket=ticket).exists():
        raise ValidationError({"detail": "Ce ticket a déjà été évalué."})
    csat = CSAT.objects.create(ticket=ticket, user=user, score=score, comment=comment or "")
    ticket.satisfaction_score = score
    ticket.save(update_fields=["satisfaction_score", "updated_at"])
    add_history(ticket, user, "rated", "satisfaction_score", "", str(score))
    return csat
