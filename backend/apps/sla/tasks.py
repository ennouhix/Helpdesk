"""Balayage périodique des SLA : dépassements et alertes avant échéance."""
from celery import shared_task
from django.utils import timezone

from apps.audit import services as audit
from apps.notifications.services import notify
from apps.sla.services import (
    business_seconds_between,
    default_calendar,
    sla_state,
)
from apps.tickets.models import Ticket, TicketHistory
from apps.tickets.services import escalate_ticket

OPEN_FOR_SLA = ["new", "qualification", "open", "assigned", "in_progress", "pending"]


@shared_task
def sweep_sla():
    now = timezone.now()
    checked = breached = alerted = 0
    tickets = Ticket.objects.filter(sla_policy__isnull=False, status__in=OPEN_FOR_SLA).select_related(
        "sla_policy", "sla_policy__calendar", "assignee", "requester", "team"
    )
    for ticket in tickets:
        checked += 1
        state = sla_state(ticket, now)
        if not state or state["paused"]:
            continue
        recipients = [u for u in [ticket.assignee, ticket.requester] if u]
        changed_fields = []

        # Prise en charge
        if not ticket.first_response_at and not ticket.response_breached and ticket.response_due_at and ticket.response_due_at <= now:
            ticket.response_breached = True
            changed_fields.append("response_breached")
            breached += 1
            msg = f"Le SLA de prise en charge du ticket {ticket.number} est dépassé."
            TicketHistory.objects.create(ticket=ticket, action="sla_response_breached", new_value=msg)
            if ticket.assignee:
                notify(ticket.assignee, "SLA dépassé", msg, kind="sla", link=f"/tickets/{ticket.id}")
            escalate_ticket(ticket, None, msg, auto=True)
        # Résolution
        if not ticket.resolved_at and not ticket.resolution_breached and ticket.resolution_due_at and ticket.resolution_due_at <= now:
            ticket.resolution_breached = True
            changed_fields.append("resolution_breached")
            breached += 1
            msg = f"Le SLA de résolution du ticket {ticket.number} est dépassé."
            TicketHistory.objects.create(ticket=ticket, action="sla_resolution_breached", new_value=msg)
            if ticket.assignee:
                notify(ticket.assignee, "SLA dépassé", msg, kind="sla", link=f"/tickets/{ticket.id}")
            escalate_ticket(ticket, None, msg, auto=True)

        # Alerte avant échéance (seuil warn_percent) : calcul en temps ouvré réel
        warn = (ticket.sla_policy.warn_percent if ticket.sla_policy else 80) / 100.0
        if not ticket.resolved_at and not ticket.resolution_breached and ticket.resolution_due_at and not ticket.sla_alerted:
            cal = ticket.sla_policy.calendar or default_calendar()
            total = business_seconds_between(ticket.created_at, ticket.resolution_due_at, cal)
            elapsed = business_seconds_between(ticket.created_at, now, cal)
            if total > 0 and elapsed >= total * warn:
                ticket.sla_alerted = True
                changed_fields.append("sla_alerted")
                alerted += 1
                msg = f"Alerte SLA : le ticket {ticket.number} approche de son échéance de résolution."
                TicketHistory.objects.create(ticket=ticket, action="sla_warning", new_value=msg)
                target_user = ticket.assignee
                if not target_user and ticket.team:
                    membership = ticket.team.memberships.filter(is_lead=True).select_related("user").first()
                    target_user = membership.user if membership else None
                if target_user:
                    notify(target_user, "Alerte SLA", msg, kind="sla", link=f"/tickets/{ticket.id}")

        if changed_fields:
            ticket.save(update_fields=changed_fields)

    audit.log(None, "sla.sweep", "ticket", "", {"checked": checked, "breached": breached, "alerted": alerted})
    return {"checked": checked, "breached": breached, "alerted": alerted}
