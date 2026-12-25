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
    "new": {"open", "in_progress", "pending", "resolved", "closed"},
    "open": {"in_progress", "pending", "resolved", "closed"},
    "in_progress": {"pending", "resolved", "closed", "open"},
    "pending": {"in_progress", "open", "resolved", "closed"},
    "resolved": {"closed", "open"},
    "closed": {"open"},
}
REOPEN_STATUSES = {"resolved", "closed"}
OPEN_STATUSES = ["new", "open", "in_progress", "pending"]


def priority_from_urgency_impact(urgency, impact):
    """Matrice de priorité ITIL simplifiée (urgence x impact)."""
    if urgency == "high" and impact == "high":
        return "critical"
    if "high" in (urgency, impact):
        return "high"
    if urgency == "low" and impact == "low":
        return "low"
    return "normal"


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
    from apps.accounts.models import AgentProfile

    profiles = AgentProfile.objects.filter(
        user__is_active=True, availability="available", user__team_memberships__team=team
    ).select_related("user")
    best, best_load = None, None
    for profile in profiles:
        load = Ticket.objects.filter(assignee=profile.user, status__in=OPEN_STATUSES).count()
        if load >= profile.max_open_tickets:
            continue
        if best_load is None or load < best_load:
            best, best_load = profile.user, load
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
                  priority="normal", urgency="normal", impact="normal", team=None, assignee=None,
                  source="portal", assets=None, tags=None, created_at=None, auto_assign_flag=False, actor=None):
    ticket = Ticket(
        title=title.strip(),
        description=description.strip(),
        type=type,
        category=category,
        subcategory=subcategory,
        priority=priority,
        urgency=urgency,
        impact=impact,
        requester=requester,
        team=team or _team_for_category(category),
        assignee=assignee,
        source=source,
        tags=tags or [],
        created_at=created_at or timezone.now(),
    )
    ticket.save()
    if assets:
        ticket.assets.set(assets)
    sla.apply_sla(ticket, now=ticket.created_at)
    ticket.save()
    add_history(ticket, actor or requester, "created", "status", "", ticket.status)
    if ticket.sla_policy_id:
        add_history(ticket, actor or requester, "sla_applied", "sla_policy", "", f"{ticket.sla_policy.name} (réponse {ticket.response_due_at:%d/%m %H:%M}, résolution {ticket.resolution_due_at:%d/%m %H:%M})")
    if auto_assign_flag and not ticket.assignee_id:
        auto_assign(ticket, actor or requester)
    elif ticket.assignee_id:
        notify(ticket.assignee, "Nouveau ticket affecté", f"Le ticket {ticket.number} — {ticket.title} vous a été affecté.", kind="assignment", link=f"/tickets/{ticket.id}")
    if ticket.team_id and not ticket.assignee_id:
        leads = [m.user for m in ticket.team.memberships.filter(is_lead=True).select_related("user")]
        notify_many(leads, "Nouveau ticket dans votre équipe", f"Le ticket {ticket.number} — {ticket.title} attend une affectation.", kind="ticket", link=f"/tickets/{ticket.id}")
    audit.log(actor or requester, "ticket.created", "ticket", ticket.number, {"title": ticket.title, "type": ticket.type}, None)
    return ticket


def transition(ticket, new_status, actor, note=""):
    """Change le statut d'un ticket en respectant le workflow ITIL."""
    from rest_framework.exceptions import ValidationError

    old = ticket.status
    if new_status not in dict(Ticket.STATUS_CHOICES):
        raise ValidationError({"status": "Statut invalide."})
    if new_status == old:
        raise ValidationError({"status": "Le ticket est déjà dans ce statut."})
    if new_status not in VALID_TRANSITIONS.get(old, set()):
        raise ValidationError({"status": f"Transition {old} → {new_status} non autorisée."})

    now = timezone.now()
    was_paused = bool(ticket.sla_paused_at)
    is_reopen = old in REOPEN_STATUSES and new_status == "open"

    if new_status == "resolved":
        ticket.resolved_at = now
        if ticket.resolution_due_at and now > ticket.resolution_due_at and not was_paused:
            ticket.resolution_breached = True
    if new_status == "closed":
        ticket.closed_at = now
        if not ticket.resolved_at:
            ticket.resolved_at = now
    if is_reopen:
        ticket.reopened_count += 1
        ticket.resolved_at = None
        ticket.closed_at = None
        if ticket.sla_policy and ticket.resolution_breached:
            cal = ticket.sla_policy.calendar or sla.default_calendar()
            ticket.resolution_due_at = sla.add_business_seconds(now, ticket.sla_policy.resolution_minutes * 60, cal)
            ticket.resolution_breached = False
            ticket.sla_alerted = False
    ticket.status = new_status

    # Pause / reprise SLA
    policy = ticket.sla_policy
    if policy:
        if not is_reopen and not ticket.resolved_at:
            if new_status in (policy.pause_statuses or []) and not was_paused:
                sla.pause_sla(ticket, now)
                add_history(ticket, actor, "sla_paused", "status", "", new_status)
            elif was_paused and new_status not in (policy.pause_statuses or []):
                sla.resume_sla(ticket, now)
                add_history(ticket, actor, "sla_resumed", "status", "", new_status)

    ticket.save()
    add_history(ticket, actor, "reopened" if is_reopen else "status_changed", "status", old, new_status)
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
    audit.log(actor, "ticket.status_changed", "ticket", ticket.number, {"from": old, "to": new_status}, None)
    return ticket


def assign(ticket, assignee=None, team=None, actor=None):
    changes = []
    if team is not None and team != ticket.team:
        old_team = ticket.team.name if ticket.team else ""
        ticket.team = team
        changes.append(("team", old_team, team.name if team else ""))
    if assignee is not None and assignee != ticket.assignee:
        old = ticket.assignee.email if ticket.assignee else ""
        ticket.assignee = assignee
        changes.append(("assignee", old, assignee.email if assignee else ""))
    if not changes:
        return ticket
    # si on assigne un agent sans équipe et qu'il a une équipe, rattacher sa première équipe
    if assignee and not ticket.team_id:
        membership = assignee.team_memberships.select_related("team").first()
        if membership:
            ticket.team = membership.team
            changes.append(("team", "", membership.team.name))
    if not ticket.first_response_at and ticket.status == "new":
        ticket.status = "open"
        add_history(ticket, actor, "status_changed", "status", "new", "open")
    ticket.save()
    for field, old, new in changes:
        add_history(ticket, actor, "assigned" if field == "assignee" else "team_changed", field, old, new)
    if assignee:
        notify(assignee, "Ticket affecté", f"Le ticket {ticket.number} — {ticket.title} vous a été affecté.", kind="assignment", link=f"/tickets/{ticket.id}")
    audit.log(actor, "ticket.assigned", "ticket", ticket.number, {f[0]: f[2] for f in changes}, None)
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


def merge_tickets(source, target, actor):
    from rest_framework.exceptions import ValidationError

    if source.pk == target.pk:
        raise ValidationError({"target": "Impossible de fusionner un ticket avec lui-même."})
    if target.merged_into_id:
        raise ValidationError({"target": "Le ticket cible est déjà fusionné."})
    source.comments.update(ticket=target)
    source.attachments.update(ticket=target)
    add_history(target, actor, "merged_from", "merged", "", source.number)
    add_history(source, actor, "merged_into", "merged_into", "", target.number)
    source.merged_into = target
    source.status = "closed"
    source.closed_at = timezone.now()
    source.save(update_fields=["merged_into", "status", "closed_at", "updated_at"])
    notify(target.requester, "Tickets fusionnés", f"Votre ticket {source.number} a été fusionné dans le ticket {target.number}.", kind="ticket", link=f"/tickets/{target.id}")
    audit.log(actor, "ticket.merged", "ticket", source.number, {"target": target.number}, None)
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
