import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.models import User
from apps.assets.models import Asset, AssetHistory
from apps.changes.models import ChangeRequest
from apps.knowledge.models import Article, ArticleFeedback
from apps.problems.models import Problem
from apps.tickets import services as ticket_services
from tests.conftest import PASSWORD, auth_client


@pytest.fixture
def manager_client(manager_user):
    return auth_client(manager_user)


@pytest.mark.django_db
def test_problem_link_publish_and_recurring(manager_client, requester_client, category, sla_policies, manager_user):
    t1 = ticket_services.create_ticket(requester=User.objects.get(email="requester@test.local"), title="Problème VPN bureau", description="VPN coupe en boucle sur le bureau", category=category, priority="high")
    t2 = ticket_services.create_ticket(requester=User.objects.get(email="requester@test.local"), title="VPN instable réunion", description="VPN instable pendant les réunions", category=category, priority="high")
    t3 = ticket_services.create_ticket(requester=User.objects.get(email="requester@test.local"), title="VPN ne répond plus", description="VPN ne répond plus, déconnexions en boucle", category=category, priority="high")
    r = manager_client.post("/api/v1/problems/", {"title": "Instabilité VPN", "description": "Récurrence", "category": category.id, "priority": "high"}, format="json")
    assert r.status_code == 201, r.data
    pid = r.data["id"]
    r = manager_client.post(f"/api/v1/problems/{pid}/incidents/", {"ticket_ids": [t1.id, t2.id]}, format="json")
    assert r.status_code == 200 and r.data["incident_count"] == 2
    assert r.data["status"] == "investigating"
    # publication impossible sans analyse
    assert manager_client.post(f"/api/v1/problems/{pid}/publish/", {}, format="json").status_code == 400
    r = manager_client.patch(f"/api/v1/problems/{pid}/", {"root_cause": "Firmware routeur", "workaround": "Redémarrer le concentrateur", "permanent_fix": "Mise à jour firmware"}, format="json")
    assert r.status_code == 200
    assert r.data["status"] == "resolved"
    r = manager_client.post(f"/api/v1/problems/{pid}/publish/", {"is_public": True}, format="json")
    assert r.status_code == 201
    art = Article.objects.get(pk=r.data["article_id"])
    assert "Firmware routeur" in art.body and art.problem_id == pid
    # détection des incidents récurrents
    rec = manager_client.get("/api/v1/ai/recurring/")
    assert rec.status_code == 200
    assert any(pid_t in c["ticket_ids"] for c in rec.data["clusters"] for pid_t in [t1.id, t2.id, t3.id])


@pytest.mark.django_db
def test_change_workflow_with_approval(manager_client, admin_client, manager_user, admin_user, requester_user):
    r = manager_client.post("/api/v1/changes/", {
        "title": "Mise à jour firmware VPN", "description": "Correctif routeur", "change_type": "normal",
        "risk_level": "medium", "impact_description": "Coupure 15 min", "rollback_plan": "Restaurer config", "requester": manager_user.id,
    }, format="json")
    assert r.status_code == 201, r.data
    cid = r.data["id"]
    assert r.data["number"] == "CH-0001" and r.data["status"] == "draft"
    # soumission sans approbateurs désignés -> candidats par défaut (manager, itsm_admin, admin)
    r = manager_client.post(f"/api/v1/changes/{cid}/submit/", {"approver_ids": [admin_user.id]}, format="json")
    assert r.status_code == 200 and r.data["status"] == "pending_approval"
    # un approbateur non désigné ne peut pas décider
    assert manager_client.post(f"/api/v1/changes/{cid}/decide/", {"decision": "approved"}, format="json").status_code == 400
    r = admin_client.post(f"/api/v1/changes/{cid}/decide/", {"decision": "approved", "comment": "OK"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "approved"
    r = manager_client.post(f"/api/v1/changes/{cid}/schedule/", {"planned_start": "2026-12-30T10:00:00Z", "planned_end": "2026-12-30T12:00:00Z"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "scheduled"
    assert manager_client.post(f"/api/v1/changes/{cid}/start/", {}, format="json").data["status"] == "in_progress"
    assert manager_client.post(f"/api/v1/changes/{cid}/complete/", {"completion_notes": "Réalisé"}, format="json").data["status"] == "completed"
    # changement standard approuvé automatiquement
    r = manager_client.post("/api/v1/changes/", {"title": "Standard", "description": "x", "change_type": "standard", "impact_description": "Aucun", "rollback_plan": "N/A"}, format="json")
    cid2 = r.data["id"]
    r = manager_client.post(f"/api/v1/changes/{cid2}/submit/", {}, format="json")
    assert r.data["status"] == "approved"
    cab = manager_client.post("/api/v1/cab-meetings/", {"title": "CAB test", "date": "2026-12-28T10:00:00Z"}, format="json")
    assert cab.status_code == 201


@pytest.mark.django_db
def test_knowledge_visibility_search_and_feedback(manager_client, requester_client, agent_user, requester_user):
    pub = manager_client.post("/api/v1/kb/articles/", {"title": "Guide VPN public", "body": "Comment se connecter au VPN", "is_public": True, "status": "published", "tags": ["vpn"]}, format="json")
    private = manager_client.post("/api/v1/kb/articles/", {"title": "Procédure interne escalade", "body": "Escalade N2 N3", "is_public": False, "status": "published"}, format="json")
    assert pub.status_code == 201 and private.status_code == 201, pub.data
    # le demandeur ne voit que l'article public
    lst = requester_client.get("/api/v1/kb/articles/")
    titles = [a["title"] for a in lst.data["results"]]
    assert "Guide VPN public" in titles and "Procédure interne escalade" not in titles
    assert requester_client.get(f"/api/v1/kb/articles/{private.data['id']}/").status_code == 404
    # recherche
    s = requester_client.get("/api/v1/kb/articles/?q=VPN")
    assert s.data["count"] == 1
    # le demandeur ne peut pas écrire
    assert requester_client.post("/api/v1/kb/articles/", {"title": "Hack", "body": "x"}, format="json").status_code == 403
    # vote utilité
    r = requester_client.post(f"/api/v1/kb/articles/{pub.data['id']}/feedback/", {"is_helpful": True}, format="json")
    assert r.status_code == 200 and r.data["helpful_count"] == 1
    r = requester_client.post(f"/api/v1/kb/articles/{pub.data['id']}/feedback/", {"is_helpful": False}, format="json")
    assert r.data["helpful_count"] == 0 and r.data["not_helpful_count"] == 1
    # compteur de vues
    seen = requester_client.get(f"/api/v1/kb/articles/{pub.data['id']}/")
    assert seen.status_code == 200
    assert Article.objects.get(pk=pub.data["id"]).views >= 1


@pytest.mark.django_db
def test_assets_lifecycle_and_assignment(manager_client, requester_user):
    r = manager_client.post("/api/v1/assets/", {
        "name": "PC portable Dell", "asset_type": "computer", "manufacturer": "Dell", "serial_number": "SER-001", "status": "in_stock", "location": "Magasin",
    }, format="json")
    assert r.status_code == 201, r.data
    aid = r.data["id"]
    assert r.data["asset_tag"] == "AST-0001"
    r = manager_client.post(f"/api/v1/assets/{aid}/assign/", {"user_id": requester_user.id, "note": "Remise au collaborateur"}, format="json")
    assert r.status_code == 200 and r.data["assigned_to"]["id"] == requester_user.id and r.data["status"] == "in_use"
    assert any(h["action"] == "assigned" for h in r.data["history"])
    r = manager_client.post(f"/api/v1/assets/{aid}/unassign/", {}, format="json")
    assert r.status_code == 200 and r.data["assigned_to"] is None and r.data["status"] == "in_stock"
    # numéro de série unique
    dup = manager_client.post("/api/v1/assets/", {"name": "Doublon", "asset_type": "computer", "serial_number": "SER-001"}, format="json")
    assert dup.status_code == 400
    # licence logicielle
    lic = manager_client.post("/api/v1/assets/", {"name": "Microsoft 365", "asset_type": "software", "license_seats": 100, "license_expires": "2026-12-31"}, format="json")
    assert lic.status_code == 201 and lic.data["license_expiring_soon"] is True
    # un demandeur ne voit pas le parc
    from apps.accounts.models import User as U
    req = U.objects.get(email="requester@test.local")
    assert auth_client(req).get("/api/v1/assets/").status_code == 403


@pytest.mark.django_db
def test_teams_agents_departments_and_agent_profile(manager_client, admin_client, agent_user, requester_user, team, department):
    t = manager_client.post("/api/v1/teams/", {"name": "Support N3", "description": "Infra"}, format="json")
    assert t.status_code == 201, t.data
    team_id = t.data["id"]
    r = manager_client.post(f"/api/v1/teams/{team_id}/members/", {"user_id": agent_user.id, "is_lead": True}, format="json")
    assert r.status_code == 200 and r.data["member_count"] == 1
    agents = manager_client.get("/api/v1/agents/")
    assert agents.status_code == 200
    prof = manager_client.get("/api/v1/agents/")
    # mise à jour de sa disponibilité par un agent
    from tests.conftest import auth_client as ac
    c = ac(agent_user)
    r = c.patch("/api/v1/agents/me/", {"availability": "away"}, format="json")
    assert r.status_code == 200 and r.data["availability"] == "away"
    # un demandeur ne peut pas gérer les équipes
    assert ac(requester_user).post("/api/v1/teams/", {"name": "Hack"}, format="json").status_code == 403


@pytest.mark.django_db
def test_notifications_center(requester_client, requester_user, category, sla_policies):
    from apps.notifications.services import notify

    notify(requester_user, "Test notif", "Message de test", kind="info", link="/tickets")
    r = requester_client.get("/api/v1/notifications/")
    assert r.status_code == 200 and r.data["count"] == 1
    assert requester_client.get("/api/v1/notifications/unread-count/").data["count"] == 1
    nid = r.data["results"][0]["id"]
    r = requester_client.patch(f"/api/v1/notifications/{nid}/", {"is_read": True}, format="json")
    assert r.status_code == 200 and r.data["is_read"] is True
    assert requester_client.get("/api/v1/notifications/unread-count/").data["count"] == 0


@pytest.mark.django_db
def test_dashboard_and_exports(manager_client, agent_client, requester_client, requester_user, agent_user, category, team, sla_policies):
    t = ticket_services.create_ticket(requester=requester_user, title="Panne réseau", description="d", priority="high", category=category, team=team, assignee=agent_user)
    ticket_services.transition(t, "resolved", agent_user)
    # le demandeur n'a pas accès au reporting ; un agent N1 consulte le dashboard agrégé
    assert requester_client.get("/api/v1/reports/dashboard/").status_code == 403
    assert agent_client.get("/api/v1/reports/dashboard/").status_code == 200
    r = manager_client.get("/api/v1/reports/dashboard/?period=30d")
    assert r.status_code == 200, r.data
    kpis = r.data["kpis"]
    assert kpis["total"] == 1 and kpis["resolved"] == 1 and kpis["resolution_rate"] == 100.0
    assert kpis["sla_compliance"] == 100.0
    assert len(r.data["charts"]["trend"]) == 30
    assert r.data["charts"]["by_category"][0]["category"] == "Réseau"
    csv = manager_client.get("/api/v1/reports/export/?export=csv")
    assert csv.status_code == 200 and b"TK-000001" in csv.content
    xlsx = manager_client.get("/api/v1/reports/export/?export=xlsx")
    assert xlsx.status_code == 200 and xlsx["Content-Type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    pdf = manager_client.get("/api/v1/reports/export/?export=pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    # filtre par équipe
    r2 = manager_client.get(f"/api/v1/reports/dashboard/?team={team.id}")
    assert r2.data["kpis"]["total"] == 1
    r3 = manager_client.get("/api/v1/reports/dashboard/?priority=low")
    assert r3.data["kpis"]["total"] == 0


@pytest.mark.django_db
def test_ai_suggest_similar_insights_and_assistant(agent_client, requester_client, requester_user, agent_user, category, sla_policies):
    r = agent_client.post("/api/v1/ai/suggest/", {"title": "VPN ne se connecte plus", "description": "erreur d'authentification VPN, mot de passe"}, format="json")
    assert r.status_code == 200
    assert r.data["category"]["id"] == category.id
    assert r.data["priority"] in ("normal", "high", "critical")
    assert r.data["team"]["name"] == "Support N1"
    # tickets similaires
    t = ticket_services.create_ticket(requester=requester_user, title="Problème VPN", description="Le VPN affiche une erreur d'authentification", category=category, priority="high")
    r = requester_client.post("/api/v1/ai/similar/", {"title": "VPN authentification impossible", "description": "erreur VPN"}, format="json")
    assert r.data["results"] and r.data["results"][0]["number"] == t.number
    # insights sur ticket
    r = agent_client.get(f"/api/v1/tickets/{t.id}/ai-insights/")
    assert r.status_code == 200
    assert r.data["summary"] and r.data["sentiment"]["label"] in ("positive", "neutral", "negative")
    # assistant
    a = requester_client.post("/api/v1/ai/assistant/", {"message": "Comment déclarer un incident ?"}, format="json")
    assert a.status_code == 200 and a.data["intent"] == "how_to_create"
    a2 = requester_client.post("/api/v1/ai/assistant/", {"message": "Où en est mon ticket ?"}, format="json")
    assert a2.data["intent"] == "my_tickets" and t.number in a2.data["answer"]
