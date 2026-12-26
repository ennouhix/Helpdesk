import pytest

from apps.accounts.models import Department, User
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.tickets import services as ticket_services
from apps.tickets.models import Ticket, TicketHistory
from tests.conftest import auth_client, PASSWORD


@pytest.fixture
def second_department(db):
    return Department.objects.create(name="Technique")


def _create_via_api(client, **extra):
    payload = {"title": "Panne imprimante", "description": "L'imprimante ne répond plus", "type": "incident"}
    payload.update(extra)
    r = client.post("/api/v1/tickets/", payload, format="json")
    assert r.status_code == 201, r.data
    return r.data


def test_workflow_qualification_then_assign(agent_client, agent_user, requester_user, category, team, sla_policies):
    t = _create_via_api(agent_client, requester_id=requester_user.id)
    assert t["status"] == "new" and t["is_major"] is False

    r = agent_client.post(
        f"/api/v1/tickets/{t['id']}/qualify/",
        {"category": category.id, "priority": "high", "impact": "high", "urgency": "high", "team_id": team.id},
        format="json",
    )
    assert r.status_code == 200, r.data
    assert r.data["status"] == "qualification"
    assert r.data["category"] == category.id and r.data["priority"] == "high"

    r = agent_client.post(
        f"/api/v1/tickets/{t['id']}/assign/", {"assignee_id": agent_user.id}, format="json"
    )
    assert r.status_code == 200, r.data
    assert r.data["status"] == "assigned" and r.data["assignee"]["id"] == agent_user.id

    r = agent_client.post(f"/api/v1/tickets/{t['id']}/transition/", {"status": "in_progress"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "in_progress"

    # Un demandeur ne peut pas effectuer de transition arbitraire.
    other = auth_client(requester_user)
    r = other.post(f"/api/v1/tickets/{t['id']}/transition/", {"status": "resolved"}, format="json")
    assert r.status_code in (403, 404)


def test_critical_incident_auto_escalates(agent_client, manager_user, requester_user, team, sla_policies):
    t = _create_via_api(agent_client, requester_id=requester_user.id, priority="critical")
    assert t["is_major"] is True and t["criticality"] == "critical"
    assert TicketHistory.objects.filter(ticket_id=t["id"], action="escalated").exists()
    assert Notification.objects.filter(user=manager_user, kind="sla").exists()

    # Idempotence de l'escalade manuelle.
    r = agent_client.post(f"/api/v1/tickets/{t['id']}/escalate/", {"reason": "déjà escaladé"}, format="json")
    assert r.status_code == 200 and r.data["is_major"] is True
    assert TicketHistory.objects.filter(ticket_id=t["id"], action="escalated").count() == 1


def test_transfer_ticket_between_agents(agent_client, agent_user, agent2_user, requester_user, team, sla_policies):
    t = _create_via_api(agent_client, requester_id=requester_user.id)
    r = agent_client.post(
        f"/api/v1/tickets/{t['id']}/assign/", {"assignee_id": agent_user.id}, format="json"
    )
    assert r.status_code == 200, r.data

    r = agent_client.post(
        f"/api/v1/tickets/{t['id']}/transfer/",
        {"assignee_id": agent2_user.id, "note": "Compétence réseau requise"},
        format="json",
    )
    assert r.status_code == 200, r.data
    assert r.data["assignee"]["id"] == agent2_user.id
    assert r.data["status"] == "assigned"
    assert TicketHistory.objects.filter(ticket_id=t["id"], action="transferred").exists()
    assert Notification.objects.filter(user=agent2_user, kind="assignment").exists()
    assert Notification.objects.filter(user=agent_user, title="Ticket transféré").exists()

    r = agent_client.post(
        f"/api/v1/tickets/{t['id']}/transfer/", {"assignee_id": agent2_user.id}, format="json"
    )
    assert r.status_code == 400


def test_global_search_respects_permissions(
    agent_client, requester_client, agent_user, requester_user, requester2_user, category, team, manager_user
):
    own = _create_via_api(agent_client, requester_id=requester_user.id, title="Bug VPN Doublon Unique")
    _create_via_api(agent_client, requester_id=requester2_user.id, title="Bug VPN Autre Demandeur")

    r = agent_client.get("/api/v1/search/", {"q": "VPN Doublon Unique"})
    assert r.status_code == 200, r.data
    assert len(r.data["tickets"]) == 1 and r.data["tickets"][0]["id"] == own["id"]

    r = requester_client.get("/api/v1/search/", {"q": "VPN"})
    assert r.status_code == 200
    assert {t["id"] for t in r.data["tickets"]} == {own["id"]}

    r = requester_client.get("/api/v1/search/", {"q": "a"})
    assert r.status_code == 200 and r.data["total"] == 0

    r = requester_client.get("/api/v1/search/", {"q": "VPN Doublon Unique"})
    assert r.status_code == 200 and len(r.data["tickets"]) == 1


def test_notification_preferences(agent_client, agent_user):
    r = agent_client.get("/api/v1/notifications/preferences/")
    assert r.status_code == 200 and r.data["email_enabled"] is True and r.data["muted_kinds"] == []

    r = agent_client.patch(
        "/api/v1/notifications/preferences/",
        {"muted_kinds": ["status"], "email_enabled": False, "in_app_enabled": True},
        format="json",
    )
    assert r.status_code == 200 and r.data["muted_kinds"] == ["status"]

    assert notify(agent_user, "Test", "Masqué", kind="status") is None
    assert not Notification.objects.filter(user=agent_user, title="Test").exists()
    assert notify(agent_user, "Test OK", "Visible", kind="info") is not None
    assert Notification.objects.filter(user=agent_user, title="Test OK").exists()

    r = agent_client.patch(
        "/api/v1/notifications/preferences/", {"muted_kinds": ["inconnu"]}, format="json"
    )
    assert r.status_code == 400


def test_dashboard_department_filter(manager_user, agent_client, requester_user, second_department, team, sla_policies, category):
    other = User.objects.create_user(
        email="req-tech@test.local", password=PASSWORD, first_name="Tech", last_name="User",
        role="requester", department=second_department,
    )
    t1 = _create_via_api(agent_client, requester_id=requester_user.id, title="Ticket Finance")
    _create_via_api(agent_client, requester_id=other.id, title="Ticket Technique")

    client = auth_client(manager_user)
    r = client.get("/api/v1/reports/dashboard/", {"department": requester_user.department_id, "period": "all"})
    assert r.status_code == 200, r.data
    assert r.data["kpis"]["total"] == 1
    k = r.data["kpis"]
    assert "backlog" in k and "fcr_rate" in k and k["backlog"] >= 0

    r = client.get("/api/v1/reports/dashboard/", {"department": second_department.id, "period": "all"})
    assert r.status_code == 200 and r.data["kpis"]["total"] == 1
