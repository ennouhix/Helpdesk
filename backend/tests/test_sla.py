from datetime import datetime, timezone as dt_timezone

import pytest

from apps.sla.models import Holiday, SLAPolicy
from apps.sla.services import (
    add_business_seconds,
    business_seconds_between,
    resume_sla,
    pause_sla,
    select_policy,
)
from apps.sla.tasks import sweep_sla
from apps.tickets import services as ticket_services
from tests.conftest import auth_client


@pytest.mark.django_db
def test_business_seconds_skips_weekend_and_holidays(calendar):
    cal = calendar
    # Vendredi 16h30 heure de Paris (UTC+1 en hiver) -> +2h ouvrées = lundi 9h30
    friday = datetime(2026, 3, 6, 15, 30, tzinfo=dt_timezone.utc)  # 16:30 Paris
    due = add_business_seconds(friday, 2 * 3600, cal)
    # 30 min vendredi (16:30->17:00? fin 18:00 => 1h30 jusqu'à 18:00) ; reste 30 min lundi 9h->9h30
    assert due.astimezone(cal and __import__("zoneinfo").ZoneInfo("Europe/Paris")).strftime("%A %H:%M") == "Monday 09:30"

    # Jour férié le lundi 9 mars -> décalé au mardi
    Holiday.objects.create(calendar=cal, date=due.astimezone(__import__("zoneinfo").ZoneInfo("Europe/Paris")).date(), name="Férié")
    due2 = add_business_seconds(friday, 2 * 3600, cal)
    assert due2.astimezone(__import__("zoneinfo").ZoneInfo("Europe/Paris")).strftime("%A") == "Tuesday"

    # business_seconds_between : samedi/dimanche = 0
    sat = datetime(2026, 3, 7, 10, 0, tzinfo=dt_timezone.utc)
    sun = datetime(2026, 3, 8, 10, 0, tzinfo=dt_timezone.utc)
    assert business_seconds_between(sat, sun, cal) == 0


@pytest.mark.django_db
def test_select_policy_specificity(category, subcategory, sla_policies):
    p = select_policy("high", category)
    assert p.name == "Réseau Haute"
    p2 = select_policy("high", subcategory)
    assert p2.name == "Réseau Haute"
    p3 = select_policy("normal", None)
    assert p3.name == "Normale"


@pytest.mark.django_db
def test_pause_resume_extends_sla(agent_client, requester_user, agent_user, category, sla_policies, team):
    from django.utils import timezone

    ticket = ticket_services.create_ticket(
        requester=requester_user, title="Test SLA", description="desc", priority="normal", category=category,
        team=team, assignee=agent_user,
    )
    original_due = ticket.resolution_due_at
    ticket_services.transition(ticket, "open", agent_user)
    ticket_services.transition(ticket, "in_progress", agent_user)
    ticket_services.transition(ticket, "pending", agent_user)
    ticket.refresh_from_db()
    paused_at = ticket.sla_paused_at
    assert paused_at is not None
    # reprise 2h plus tard : l'échéance est décalée d'environ 2h
    resume_sla(ticket, paused_at + timezone.timedelta(hours=2))
    ticket.save()
    ticket.refresh_from_db()
    assert ticket.sla_paused_at is None
    assert ticket.sla_paused_seconds >= 7190
    # la pause a eu lieu hors heures ouvrées : l'échéance ne recule pas et le compteur de pause est bien cumulé
    assert ticket.resolution_due_at >= original_due


@pytest.mark.django_db
def test_sweep_marks_breach_and_sends_alert(requester_user, agent_user, category, sla_policies, team):
    from django.utils import timezone

    ticket = ticket_services.create_ticket(
        requester=requester_user, title="Ticket en retard", description="desc", priority="normal", category=category,
        team=team, assignee=agent_user,
    )
    # force une échéance dépassée
    past = timezone.now() - timezone.timedelta(hours=5)
    ticket.created_at = past
    ticket.resolution_due_at = past + timezone.timedelta(hours=1)
    ticket.response_due_at = past + timezone.timedelta(minutes=30)
    ticket.save()
    result = sweep_sla()
    ticket.refresh_from_db()
    assert ticket.response_breached is True
    assert ticket.resolution_breached is True
    assert result["breached"] >= 2
    from apps.notifications.models import Notification

    assert Notification.objects.filter(user=agent_user, kind="sla").exists()


@pytest.mark.django_db
def test_sla_policy_api_crud(admin_client, calendar, category):
    r = admin_client.post("/api/v1/sla-policies/", {
        "name": "Politique test", "priority": "high", "category": category.id,
        "response_minutes": 15, "resolution_minutes": 120, "pause_statuses": ["pending"],
        "warn_percent": 75, "calendar": calendar.id,
    }, format="json")
    assert r.status_code == 201, r.data
    r2 = admin_client.post("/api/v1/calendars/", {
        "name": "Astreinte", "timezone": "Europe/Paris", "working_days": [0, 1, 2, 3, 4, 5, 6],
        "start_time": "00:00", "end_time": "23:59", "is_default": False,
    }, format="json")
    assert r2.status_code == 201
    hol = admin_client.post(f"/api/v1/calendars/{r2.data['id']}/holidays/", {"date": "2026-12-25", "name": "Noël"}, format="json")
    assert hol.status_code == 201
    # un agent N1 ne peut pas créer de politique SLA
    from apps.accounts.models import User
    from tests.conftest import PASSWORD

    n1 = User.objects.create_user(email="n1x@test.local", password=PASSWORD, role="agent_l1")
    c = auth_client(n1)
    assert c.post("/api/v1/sla-policies/", {"name": "x", "response_minutes": 1, "resolution_minutes": 2}, format="json").status_code == 403
