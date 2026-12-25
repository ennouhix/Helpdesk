import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.notifications.models import Notification
from apps.tickets.models import Ticket, TicketHistory
from tests.conftest import auth_client


def _create(client, **overrides):
    payload = {
        "title": "Impossible de se connecter au VPN",
        "description": "Le client VPN affiche une erreur d'authentification depuis ce matin.",
        "type": "incident",
        "urgency": "high",
        "impact": "high",
    }
    payload.update(overrides)
    return client.post("/api/v1/tickets/", payload, format="json")


@pytest.mark.django_db
def test_create_ticket_number_sla_history_and_priority(requester_client, requester_user, category, sla_policies):
    resp = _create(requester_client, category=category.id)
    assert resp.status_code == 201, resp.data
    data = resp.data
    assert data["number"] == "TK-000001"
    assert data["priority"] == "critical"  # urgence haute + impact haut
    assert data["status"] == "new"
    assert data["requester"]["email"] == requester_user.email
    assert data["sla_policy"] is not None
    assert data["response_due_at"] and data["resolution_due_at"]
    actions = [h["action"] for h in data["history"]]
    assert "created" in actions and "sla_applied" in actions
    # numéro suivant
    resp2 = _create(requester_client, title="Deuxième ticket réseau")
    assert resp2.data["number"] == "TK-000002"


@pytest.mark.django_db
def test_requester_isolation(requester_client, requester_user, requester2_user, category, sla_policies):
    t = _create(requester_client, category=category.id).data
    other = auth_client(requester2_user)
    assert other.get(f"/api/v1/tickets/{t['id']}/").status_code == 404
    lst = other.get("/api/v1/tickets/")
    assert lst.status_code == 200 and lst.data["count"] == 0
    # le demandeur ne peut pas affecter ni changer le statut vers résolu sans droit transition
    assert other.post(f"/api/v1/tickets/{t['id']}/assign/", {"assignee_id": requester2_user.id}, format="json").status_code in (403, 404)


@pytest.mark.django_db
def test_agent_full_workflow(agent_client, agent_user, requester_user, requester2_user, category, team, sla_policies, agent2_user):
    req_client = auth_client(requester2_user)
    t = _create(req_client, category=category.id).data
    tid = t["id"]
    agent = agent_client

    # affectation manuelle -> statut open + notification
    r = agent.post(f"/api/v1/tickets/{tid}/assign/", {"assignee_id": agent_user.id, "team_id": team.id}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["assignee"]["id"] == agent_user.id and r.data["status"] == "open"
    assert Notification.objects.filter(user=agent_user, kind="assignment").exists()

    # transition open -> in_progress
    r = agent.post(f"/api/v1/tickets/{tid}/transition/", {"status": "in_progress"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "in_progress"

    # commentaire public -> first_response_at
    r = agent.post(f"/api/v1/tickets/{tid}/comments/", {"body": "Bonjour, nous investiguons.", "is_internal": False}, format="json")
    assert r.status_code == 201
    detail = agent.get(f"/api/v1/tickets/{tid}/").data
    assert detail["first_response_at"] is not None

    # note interne : visible par l'agent, invisible par le demandeur
    r = agent.post(f"/api/v1/tickets/{tid}/comments/", {"body": "Note interne : reset du compte", "is_internal": True}, format="json")
    assert r.status_code == 201
    req_detail = req_client.get(f"/api/v1/tickets/{tid}/").data
    assert all(not c["is_internal"] for c in req_detail["comments"])
    assert any(c["is_internal"] for c in agent.get(f"/api/v1/tickets/{tid}/").data["comments"])

    # transition invalide new -> ? puis transition pending (pause SLA)
    assert agent.post(f"/api/v1/tickets/{tid}/transition/", {"status": "new"}, format="json").status_code == 400
    r = agent.post(f"/api/v1/tickets/{tid}/transition/", {"status": "pending"}, format="json")
    assert r.status_code == 200 and r.data["sla_paused_at"] is not None
    r = agent.post(f"/api/v1/tickets/{tid}/transition/", {"status": "in_progress"}, format="json")
    assert r.status_code == 200 and r.data["sla_paused_at"] is None and r.data["sla_paused_seconds"] >= 0

    # résolution
    r = agent.post(f"/api/v1/tickets/{tid}/transition/", {"status": "resolved", "note": "Corrigé."}, format="json")
    assert r.status_code == 200 and r.data["status"] == "resolved" and r.data["resolved_at"] is not None

    # CSAT (par le demandeur)
    r = req_client.post(f"/api/v1/tickets/{tid}/rate/", {"score": 5, "comment": "Parfait"}, format="json")
    assert r.status_code == 201
    assert req_client.post(f"/api/v1/tickets/{tid}/rate/", {"score": 4}, format="json").status_code == 400

    # réouverture par le demandeur
    r = req_client.post(f"/api/v1/tickets/{tid}/reopen/", {}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["status"] == "open" and r.data["reopened_count"] == 1 and r.data["resolved_at"] is None

    # historique complet
    actions = [h["action"] for h in r.data["history"]]
    for expected in ["created", "assigned", "status_changed", "commented", "first_response", "sla_paused", "sla_resumed", "rated", "reopened"]:
        assert expected in actions, f"{expected} manquant dans {actions}"


@pytest.mark.django_db
def test_agent_can_create_for_requester_and_auto_assign(agent_client, agent_user, requester_user, category, team, sla_policies):
    r = _create(agent_client, category=category.id, requester_id=requester_user.id, type="request", priority="normal")
    assert r.status_code == 201
    assert r.data["requester"]["id"] == requester_user.id
    tid = r.data["id"]
    r2 = agent_client.post(f"/api/v1/tickets/{tid}/auto-assign/", {}, format="json")
    assert r2.status_code == 200
    assert r2.data["assigned"] is True
    assert r2.data["ticket"]["assignee"]["id"] == agent_user.id
    assert r2.data["ticket"]["team"] == team.id
    assert r2.data["ticket"]["team_name"] == team.name


@pytest.mark.django_db
def test_merge_and_relate_tickets(agent_client, requester_client, category, sla_policies):
    a = _create(requester_client, category=category.id).data
    b = _create(requester_client, category=category.id, title="VPN ne fonctionne plus").data
    r = agent_client.post(f"/api/v1/tickets/{a['id']}/relations/", {"to_ticket_id": b["id"], "relation_type": "related"}, format="json")
    assert r.status_code == 200
    assert r.data["relations"]["outgoing"][0]["to_number"] == b["number"]
    r = agent_client.post(f"/api/v1/tickets/{b['id']}/merge/", {"target_id": a["id"]}, format="json")
    assert r.status_code == 200
    assert r.data["number"] == a["number"]
    b_after = Ticket.objects.get(pk=b["id"])
    assert b_after.merged_into_id == a["id"]
    assert b_after.status == "closed"
    assert b["number"] in r.data["merged_ticket_numbers"]


@pytest.mark.django_db
def test_attachments_validation_and_download(requester_client, agent_client, requester2_user, category, sla_policies):
    t = _create(requester_client, category=category.id).data
    ok_file = SimpleUploadedFile("capture.png", b"\x89PNG\r\n\x1a\n" + b"0" * 50, content_type="image/png")
    r = requester_client.post(f"/api/v1/tickets/{t['id']}/attachments/", {"file": ok_file}, format="multipart")
    assert r.status_code == 201, r.data
    att_id = r.data[0]["id"]
    # téléchargement par le demandeur propriétaire
    dl = requester_client.get(f"/api/v1/attachments/{att_id}/download/")
    assert dl.status_code == 200
    # un autre demandeur n'y a pas accès
    other = auth_client(requester2_user)
    assert other.get(f"/api/v1/attachments/{att_id}/download/").status_code in (403, 404)
    # extension interdite
    bad = SimpleUploadedFile("malware.exe", b"MZ" + b"0" * 10, content_type="application/octet-stream")
    r2 = requester_client.post(f"/api/v1/tickets/{t['id']}/attachments/", {"file": bad}, format="multipart")
    assert r2.status_code == 400


@pytest.mark.django_db
def test_ticket_filters_search_and_ordering(agent_client, requester_client, category, sla_policies):
    _create(requester_client, category=category.id, title="Panne imprimante étage 2")
    _create(requester_client, category=category.id, type="request", priority="low", title="Demande de licence")
    r = agent_client.get("/api/v1/tickets/?type=request&priority=low")
    assert r.status_code == 200 and r.data["count"] == 1
    assert r.data["results"][0]["title"] == "Demande de licence"
    r = agent_client.get("/api/v1/tickets/?search=imprimante")
    assert r.data["count"] == 1
    r = agent_client.get("/api/v1/tickets/?status=open,in_progress,new")
    assert r.data["count"] == 2


@pytest.mark.django_db
def test_auditor_read_only(auditor_client, requester_client, category, sla_policies):
    t = _create(requester_client, category=category.id).data
    assert auditor_client.get("/api/v1/tickets/").data["count"] == 1
    assert auditor_client.get(f"/api/v1/tickets/{t['id']}/").status_code == 200
    assert auditor_client.post("/api/v1/tickets/", {"title": "x" * 10, "description": "y" * 10}, format="json").status_code == 403
    assert auditor_client.post(f"/api/v1/tickets/{t['id']}/comments/", {"body": "hello"}, format="json").status_code == 403
    assert auditor_client.get("/api/v1/audit-logs/").status_code == 200


@pytest.mark.django_db
def test_internal_note_forbidden_for_requester(requester_client, category, sla_policies):
    t = _create(requester_client, category=category.id).data
    r = requester_client.post(f"/api/v1/tickets/{t['id']}/comments/", {"body": "note", "is_internal": True}, format="json")
    assert r.status_code == 400
