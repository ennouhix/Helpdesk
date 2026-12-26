"""Moteur SLA : calcul en minutes ouvrées, pause, reprise, sélection de politique."""
from datetime import datetime, time, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.sla.models import Calendar, SLAPolicy


def default_calendar():
    cal = Calendar.objects.filter(is_default=True).first() or Calendar.objects.first()
    if not cal:
        cal = Calendar.objects.create(
            name="Standard 9h-18h", working_days=[0, 1, 2, 3, 4], is_default=True
        )
    return cal


def _holidays_set(cal):
    return set(cal.holidays.values_list("date", flat=True))


def _localtime(dt, tz):
    return dt.astimezone(tz)


def _as_time(value):
    if isinstance(value, time):
        return value
    parts = str(value).split(":")
    return time(int(parts[0]), int(parts[1]), int(parts[2]) if len(parts) > 2 else 0)


def add_business_seconds(start_dt, seconds, cal):
    """Ajoute `seconds` secondes ouvrées à `start_dt` selon le calendrier."""
    if seconds <= 0:
        return start_dt
    tz = ZoneInfo(cal.timezone)
    local = _localtime(start_dt, tz)
    holidays = _holidays_set(cal)
    remaining = seconds
    day = local.date()
    guard = 0
    while remaining > 0 and guard < 3650:
        guard += 1
        if day.weekday() in cal.working_days and day not in holidays:
            w_start = datetime.combine(day, _as_time(cal.start_time), tzinfo=tz)
            w_end = datetime.combine(day, _as_time(cal.end_time), tzinfo=tz)
            cur = max(local, w_start) if day == local.date() else w_start
            if cur < w_end:
                avail = (w_end - cur).total_seconds()
                if remaining <= avail:
                    result = cur + timedelta(seconds=remaining)
                    return result.astimezone(dt_timezone.utc)
                remaining -= avail
        day = day + timedelta(days=1)
        local = datetime.combine(day, time(0, 0), tzinfo=tz)
    return (start_dt + timedelta(seconds=seconds))


def business_seconds_between(start_dt, end_dt, cal):
    """Secondes ouvrées écoulées entre deux dates (end > start)."""
    if end_dt <= start_dt:
        return 0
    tz = ZoneInfo(cal.timezone)
    holidays = _holidays_set(cal)
    cur_day = _localtime(start_dt, tz).date()
    end_day = _localtime(end_dt, tz).date()
    total = 0.0
    while cur_day <= end_day:
        if cur_day.weekday() in cal.working_days and cur_day not in holidays:
            w_start = datetime.combine(cur_day, _as_time(cal.start_time), tzinfo=tz)
            w_end = datetime.combine(cur_day, _as_time(cal.end_time), tzinfo=tz)
            seg_start = max(start_dt, w_start)
            seg_end = min(end_dt, w_end)
            if seg_end > seg_start:
                total += (seg_end - seg_start).total_seconds()
        cur_day += timedelta(days=1)
    return int(total)


def select_policy(priority, category=None):
    """Politique active la plus spécifique : catégorie > priorité ; priorité seule ; défaut."""
    qs = SLAPolicy.objects.filter(is_active=True).select_related("calendar")
    policies = list(qs)
    best, best_score = None, -1
    cat_chain = []
    node = category
    depth = 0
    while node is not None and depth < 5:
        cat_chain.append(node)
        node = node.parent
        depth += 1
    for policy in policies:
        if policy.priority and policy.priority != priority:
            continue
        score = 0
        if policy.category_id:
            if policy.category_id not in [c.id for c in cat_chain]:
                continue
            # plus la catégorie est proche, plus le score est haut
            score += 100 - cat_chain.index(policy.category) * 10
        if policy.priority:
            score += 10
        if score > best_score:
            best, best_score = policy, score
    return best


def apply_sla(ticket, now=None):
    """Calcule les échéances SLA à la création du ticket."""
    now = now or timezone.now()
    policy = select_policy(ticket.priority, ticket.category)
    if not policy:
        return None
    cal = policy.calendar or default_calendar()
    ticket.sla_policy = policy
    ticket.response_due_at = add_business_seconds(now, policy.response_minutes * 60, cal)
    ticket.resolution_due_at = add_business_seconds(now, policy.resolution_minutes * 60, cal)
    return policy


def pause_sla(ticket, now=None):
    """Met le SLA en pause si le statut y est autorisé."""
    now = now or timezone.now()
    policy = ticket.sla_policy
    if not policy or ticket.sla_paused_at:
        return False
    if ticket.status not in (policy.pause_statuses or []):
        return False
    cal = policy.calendar or default_calendar()
    ticket.sla_paused_at = now
    ticket.sla_paused_response_remaining = (
        business_seconds_between(now, ticket.response_due_at, cal) if ticket.response_due_at and ticket.response_due_at > now else 0
    )
    ticket.sla_paused_resolution_remaining = (
        business_seconds_between(now, ticket.resolution_due_at, cal) if ticket.resolution_due_at and ticket.resolution_due_at > now else 0
    )
    return True


def resume_sla(ticket, now=None):
    """Reprend le SLA : décale les échéances du temps restant."""
    now = now or timezone.now()
    policy = ticket.sla_policy
    if not policy or not ticket.sla_paused_at:
        return False
    cal = policy.calendar or default_calendar()
    paused = ticket.sla_paused_at
    ticket.sla_paused_seconds += int((now - paused).total_seconds())
    if not ticket.first_response_at and not ticket.response_breached:
        ticket.response_due_at = add_business_seconds(now, ticket.sla_paused_response_remaining or 0, cal)
    if not ticket.resolved_at and not ticket.resolution_breached:
        ticket.resolution_due_at = add_business_seconds(now, ticket.sla_paused_resolution_remaining or 0, cal)
    ticket.sla_paused_at = None
    ticket.sla_paused_response_remaining = 0
    ticket.sla_paused_resolution_remaining = 0
    return True


def sla_state(ticket, now=None):
    """Retourne l'état SLA lisible pour l'API."""
    now = now or timezone.now()
    policy = ticket.sla_policy
    if not policy:
        return None
    paused = bool(ticket.sla_paused_at)
    cal = policy.calendar or default_calendar()

    def remaining(due, paused_remaining):
        if not due:
            return None
        if paused:
            # Le temps est figé pendant la pause : on renvoie le temps ouvré restant mémorisé.
            return int(paused_remaining or 0)
        if due > now:
            return business_seconds_between(now, due, cal)
        return -business_seconds_between(due, now, cal)

    remaining_res = remaining(ticket.resolution_due_at, ticket.sla_paused_resolution_remaining)
    remaining_resp = remaining(ticket.response_due_at, ticket.sla_paused_response_remaining)
    resolution_met = None
    if ticket.resolved_at:
        resolution_met = not ticket.resolution_breached
    response_met = None
    if ticket.first_response_at:
        response_met = not ticket.response_breached
    return {
        "policy": policy.name,
        "paused": paused,
        "paused_seconds": ticket.sla_paused_seconds,
        "response_due_at": ticket.response_due_at,
        "resolution_due_at": ticket.resolution_due_at,
        "response_breached": ticket.response_breached,
        "resolution_breached": ticket.resolution_breached,
        "response_met": response_met,
        "resolution_met": resolution_met,
        "remaining_resolution_seconds": remaining_res,
        "remaining_response_seconds": remaining_resp,
        "warn_percent": policy.warn_percent,
    }
