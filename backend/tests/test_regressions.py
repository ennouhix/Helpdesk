"""Tests de non-régression des corrections de la refonte (audit, SLA, dashboard, RBAC, uploads)."""
from datetime import datetime, timezone as dt_timezone
from zoneinfo import ZoneInfo

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone as dj_timezone

from apps.audit.models import AuditLog
from apps.sla.models import SLAPolicy
from apps.sla.services import sla_state
from apps.sla import tasks as sla_tasks
from apps.tickets import services as ticket_services
from apps.tickets.models import Category, Ticket
from tests.conftest import auth_client


def _create(client, category=None, **overrides):
    payload = {
        "title": "Impossible de se connecter au VPN",
        "description": "Le client VPN affiche une erreur d'authentification depuis ce matin.",
        "type": "incident",
        "urgency": "high",
        "impact": "high",
    }
    if category is not None:
        payload["category"] = category.id
    payload.update(overrides)
    return client.post("/api/v1/tickets/", payload, format="json")


@pytest.mark.django_db
def test_create_and_transition_audit_once_with_client_ip(requester_client, requester_user, category, sla_policies):
    r = requester_client.post(
        "/api/v1/tickets/",
        {
            "title": "Audit sans doublon",
            "description": "Description suffisamment longue",
            "category": category.id,
        },
        format="json",
        HTTP_X_FORWARDED_FOR="203.0.113.42, 10.0.0.1",
    )
    assert r.status_code == 201, r.data
    assert AuditLog.objects.filter(action="ticket.created", entity_id=r.data["number"]).count() == 1
    log = AuditLog.objects.get(action="ticket.created", entity_id=r.data["number"])
    assert log.ip == "203.0.113.42"

    agent = auth_client(requester_user)
    # un demandeur ne peut pas changer le statut, on utilise l'agent pour la transition
    from apps.accounts.models import User
    from tests.conftest import PASSWORD

    agent_user = User.objects.create_user(email="audit-agent@test.local", password=PASSWORD, role="agent_l1")
    agent = auth_client(agent_user)
    r2 = agent.post(f"/api/v1/tickets/{r.data['id']}/transition/", {"status": "in_progress"}, format="json")
    assert r2.status_code == 200, r2.data
    assert AuditLog.objects.filter(action="ticket.status_changed", entity_id=r.data["number"]).count() == 1
    assert not AuditLog.objects.filter(action="ticket.transition", entity_id=r.data["number"]).exists()


@pytest.mark.django_db
def test_update_validates_subcategory_assets_and_normalizes_tags(agent_client, requester_client, category, subcategory, sla_policies):
    other_parent = Category.objects.create(name="Matériel")
    other_child = Category.objects.create(name="Imprimante", parent=other_parent)
    t = _create(requester_client, category=category).data
    tid = t["id"]

    # sous-catégorie d'une autre catégorie -> refus
    r = agent_client.patch(f"/api/v1/tickets/{tid}/", {"subcategory": other_child.id}, format="json")
    assert r.status_code == 400 and "subcategory" in r.data.get("errors", r.data)

    # sous-catégorie valide
    r = agent_client.patch(f"/api/v1/tickets/{tid}/", {"subcategory": subcategory.id}, format="json")
    assert r.status_code == 200 and r.data["subcategory"] == subcategory.id

    # actif inexistant -> refus
    r = agent_client.patch(f"/api/v1/tickets/{tid}/", {"assets": [999999]}, format="json")
    assert r.status_code == 400 and "assets" in r.data.get("errors", r.data)

    # tags nettoyés (espaces, doublons, vides, tronqués à 40, max 15)
    raw_tags = ["  vpn ", "VPN", "", "x" * 60] + [f"tag{i}" for i in range(20)]
    r = agent_client.patch(f"/api/v1/tickets/{tid}/", {"tags": raw_tags}, format="json")
    assert r.status_code == 200
    tags = r.data["tags"]
    assert len(tags) == 15
    assert tags[0] == "vpn" and tags[1] == "x" * 40
    assert len(tags[1]) == 40

    # changer de catégorie sans sous-catégorie détache l'ancienne sous-catégorie incohérente
    r = agent_client.patch(f"/api/v1/tickets/{tid}/", {"category": other_parent.id}, format="json")
    assert r.status_code == 200
    assert r.data["category"] == other_parent.id and r.data["subcategory"] is None


@pytest.mark.django_db
def test_assign_unassign_and_validation(agent_client, agent_user, agent2_user, requester_user, auditor_user, category, team, sla_policies):
    t = _create(agent_client, category=category).data
    tid = t["id"]
    r = agent_client.post(f"/api/v1/tickets/{tid}/assign/", {"assignee_id": agent_user.id, "team_id": team.id}, format="json")
    assert r.status_code == 200 and r.data["assignee"]["id"] == agent_user.id

    # désaffectation explicite : l'agent est retiré mais l'équipe reste
    r = agent_client.post(f"/api/v1/tickets/{tid}/assign/", {"assignee_id": None}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["assignee"] is None
    assert r.data["team"] == team.id

    # un demandeur ou un auditeur ne peut pas être affecté
    assert agent_client.post(f"/api/v1/tickets/{tid}/assign/", {"assignee_id": requester_user.id}, format="json").status_code == 400
    assert agent_client.post(f"/api/v1/tickets/{tid}/assign/", {"assignee_id": auditor_user.id}, format="json").status_code == 400

    # retirer l'équipe explicitement
    r = agent_client.post(f"/api/v1/tickets/{tid}/assign/", {"team_id": None}, format="json")
    assert r.status_code == 200 and r.data["team"] is None


@pytest.mark.django_db
def test_users_directory_permissions(requester_client, agent_client, requester_user, agent_user, category, sla_policies):
    # tout utilisateur authentifié peut consulter l'annuaire, en version allégée pour un demandeur
    r = requester_client.get("/api/v1/users/")
    assert r.status_code == 200 and r.data["count"] >= 2
    sample = r.data["results"][0]
    assert set(sample.keys()) == {"id", "email", "name", "role"}
    detail = requester_client.get(f"/api/v1/users/{agent_user.id}/")
    assert detail.status_code == 200 and "permissions" not in detail.data

    # les actions réservées aux agents restent interdites aux demandeurs
    assert requester_client.get("/api/v1/users/agents/").status_code == 403
    assert requester_client.get("/api/v1/users/requesters/").status_code == 403
    assert requester_client.post("/api/v1/users/", {"email": "x@test.local", "role": "agent_l1", "password": "Motdepasse@2026!"}, format="json").status_code == 403

    # un agent voit la fiche complète (pour l'affectation / création pour autrui)
    a = agent_client.get("/api/v1/users/")
    assert a.status_code == 200 and "permissions" in a.data["results"][0]
    assert agent_client.get("/api/v1/users/agents/").status_code == 200


@pytest.mark.django_db
def test_resolving_while_paused_resumes_and_clears_pause(agent_client, requester_client, category, team, sla_policies):
    t = _create(requester_client, category=category, priority="normal", urgency="normal", impact="normal").data
    tid = t["id"]
    assert agent_client.post(f"/api/v1/tickets/{tid}/transition/", {"status": "open"}, format="json").status_code == 200
    assert agent_client.post(f"/api/v1/tickets/{tid}/transition/", {"status": "in_progress"}, format="json").status_code == 200
    paused = agent_client.post(f"/api/v1/tickets/{tid}/transition/", {"status": "pending"}, format="json")
    assert paused.status_code == 200 and paused.data["sla_paused_at"] is not None
    original_due = paused.data["resolution_due_at"]

    resolved = agent_client.post(f"/api/v1/tickets/{tid}/transition/", {"status": "resolved"}, format="json")
    assert resolved.status_code == 200, resolved.data
    assert resolved.data["sla_paused_at"] is None
    assert resolved.data["resolved_at"] is not None
    assert resolved.data["resolution_due_at"] >= original_due
    actions = [h["action"] for h in resolved.data["history"]]
    assert "sla_resumed" in actions
    assert resolved.data["sla"]["paused"] is False


@pytest.mark.django_db
def test_sla_state_uses_business_seconds_and_paused_remaining(category, calendar, sla_policies):
    policy = SLAPolicy.objects.get(name="Normale")
    ticket = Ticket(
        title="SLA ouvré",
        description="desc",
        priority="normal",
        category=category,
        sla_policy=policy,
        status="open",
        created_at=datetime(2026, 3, 6, 16, 0, tzinfo=dt_timezone.utc),  # vendredi 17h Paris
        resolution_due_at=datetime(2026, 3, 9, 15, 0, tzinfo=dt_timezone.utc),  # lundi 16h Paris
    )
    sunday_noon = datetime(2026, 3, 8, 11, 0, tzinfo=dt_timezone.utc)
    state = sla_state(ticket, sunday_noon)
    # du dimanche 12h au lundi 16h il reste 7h ouvrées (et non 28h civiles)
    assert state["remaining_resolution_seconds"] == 7 * 3600

    ticket.sla_paused_at = sunday_noon
    ticket.sla_paused_resolution_remaining = 1234
    state_paused = sla_state(ticket, sunday_noon + dj_timezone.timedelta(days=1))
    assert state_paused["paused"] is True
    assert state_paused["remaining_resolution_seconds"] == 1234


@pytest.mark.django_db
def test_sweep_warning_uses_business_time(requester_user, agent_user, category, team, calendar, sla_policies, monkeypatch):
    policy = SLAPolicy.objects.get(name="Normale")
    friday_17 = datetime(2026, 3, 6, 16, 0, tzinfo=dt_timezone.utc)  # vendredi 17h Paris
    monet_due = datetime(2026, 3, 9, 15, 0, tzinfo=dt_timezone.utc)  # lundi 16h Paris
    ticket = ticket_services.create_ticket(
        requester=requester_user,
        title="Ticket week-end",
        description="desc",
        priority="normal",
        category=category,
        team=team,
        assignee=agent_user,
        created_at=friday_17,
    )
    ticket.sla_policy = policy
    ticket.status = "open"
    ticket.response_due_at = datetime(2026, 3, 6, 18, 0, tzinfo=dt_timezone.utc)
    ticket.first_response_at = datetime(2026, 3, 6, 16, 30, tzinfo=dt_timezone.utc)
    ticket.resolution_due_at = monet_due
    ticket.sla_alerted = False
    ticket.resolution_breached = False
    ticket.save()

    # dimanche 12h : 94 % du délai en temps civil, mais seulement 1h/8h ouvrées -> pas d'alerte
    sunday_noon = datetime(2026, 3, 8, 11, 0, tzinfo=dt_timezone.utc)
    with monkeypatch.context() as m:
        m.setattr(sla_tasks.timezone, "now", lambda: sunday_noon)
        sla_tasks.sweep_sla()
    ticket.refresh_from_db()
    assert ticket.sla_alerted is False

    # lundi 14h30 Paris : 1h vendredi + 5h30 lundi = 6h30/8h = 81 % -> alerte
    monday_1430 = datetime(2026, 3, 9, 13, 30, tzinfo=dt_timezone.utc)
    with monkeypatch.context() as m:
        m.setattr(sla_tasks.timezone, "now", lambda: monday_1430)
        sla_tasks.sweep_sla()
    ticket.refresh_from_db()
    assert ticket.sla_alerted is True
    assert ticket.resolution_breached is False


@pytest.mark.django_db
def test_dashboard_agent_filter_dates_and_period_all(admin_client, requester_user, agent_user, agent2_user, category, team, sla_policies):
    old = ticket_services.create_ticket(
        requester=requester_user, title="Ancien ticket", description="desc", category=category, team=team,
        assignee=agent_user, priority="normal",
        created_at=datetime(2025, 6, 15, 10, 0, tzinfo=dt_timezone.utc),
    )
    recent = ticket_services.create_ticket(
        requester=requester_user, title="Ticket récent", description="desc", category=category, team=team,
        assignee=agent2_user, priority="high",
        created_at=datetime(2026, 2, 10, 10, 0, tzinfo=dt_timezone.utc),
    )

    r = admin_client.get(f"/api/v1/reports/dashboard/?period=all&agent={agent_user.id}")
    assert r.status_code == 200, r.data
    assert r.data["kpis"]["total"] == 1
    assert r.data["charts"]["by_agent"][0]["agent_id"] == agent_user.id
    assert len(r.data["charts"]["trend"]) > 30  # période all : pas de repli sur 30 jours
    assert len(r.data["charts"]["trend"]) <= 366

    # filtres par date (format AAAA-MM-JJ)
    r = admin_client.get("/api/v1/reports/dashboard/?date_from=2026-02-01&date_to=2026-02-28")
    assert r.status_code == 200, r.data
    assert r.data["kpis"]["total"] == 1
    assert r.data["charts"]["trend"][0]["date"] == "2026-02-01"
    assert r.data["charts"]["trend"][-1]["date"] == "2026-02-28"

    # dates invalides -> 400 explicite (et non 500)
    assert admin_client.get("/api/v1/reports/dashboard/?date_from=pas-une-date").status_code == 400
    assert admin_client.get("/api/v1/reports/dashboard/?period=1y").status_code == 400
    assert admin_client.get("/api/v1/reports/dashboard/?agent=abc").status_code == 400

    # export CSV avec le même filtre agent
    csv = admin_client.get(f"/api/v1/reports/export/?export=csv&period=all&agent={agent_user.id}")
    assert csv.status_code == 200 and b"Ancien ticket" in csv.content and b"Ticket r" not in csv.content


@pytest.mark.django_db
def test_upload_signature_mismatch_rejected(requester_client, category, sla_policies):
    t = _create(requester_client, category=category).data
    fake = SimpleUploadedFile("capture.png", b"ceci n'est pas une image", content_type="image/png")
    r = requester_client.post(f"/api/v1/tickets/{t['id']}/attachments/", {"file": fake}, format="multipart")
    assert r.status_code == 400 and "file" in r.data.get("errors", r.data)
    valid = SimpleUploadedFile("capture.png", b"\x89PNG\r\n\x1a\n" + b"0" * 50, content_type="image/png")
    r2 = requester_client.post(f"/api/v1/tickets/{t['id']}/attachments/", {"file": valid}, format="multipart")
    assert r2.status_code == 201


@pytest.mark.django_db
def test_auditor_is_not_agent(requester_user, agent_user, auditor_user):
    assert requester_user.is_agent is False
    assert auditor_user.is_agent is False
    assert agent_user.is_agent is True


@pytest.mark.django_db
def test_problem_publication_is_idempotent(agent_client, requester_client, requester_user, category, sla_policies):
    from apps.accounts.models import User
    from apps.knowledge.models import Article
    from tests.conftest import PASSWORD

    manager = User.objects.create_user(email="pub-manager@test.local", password=PASSWORD, role="support_manager")
    mc = auth_client(manager)
    t = _create(requester_client, category=category).data
    p = mc.post("/api/v1/problems/", {"title": "VPN instable", "description": "Récurrence", "category": category.id, "priority": "high"}, format="json").data
    mc.post(f"/api/v1/problems/{p['id']}/incidents/", {"ticket_ids": [t["id"]]}, format="json")
    mc.patch(f"/api/v1/problems/{p['id']}/", {"root_cause": "Firmware", "workaround": "Redémarrer"}, format="json")
    r1 = mc.post(f"/api/v1/problems/{p['id']}/publish/", {}, format="json")
    assert r1.status_code == 201
    r2 = mc.post(f"/api/v1/problems/{p['id']}/publish/", {"is_public": False}, format="json")
    assert r2.status_code == 200 and r2.data["article_id"] == r1.data["article_id"]
    assert Article.objects.filter(problem_id=p["id"]).count() == 1
    assert Article.objects.get(pk=r1.data["article_id"]).is_public is False


@pytest.mark.django_db
def test_change_approval_guards(manager_user, admin_user, requester_user):
    manager_client = auth_client(manager_user)
    admin_client = auth_client(admin_user)

    payload = {
        "title": "Mise à jour routeur", "description": "Correctif", "change_type": "normal",
        "impact_description": "Faible", "rollback_plan": "Restaurer config",
    }
    c = manager_client.post("/api/v1/changes/", payload, format="json").data
    # auto-approbation interdite
    r = manager_client.post(f"/api/v1/changes/{c['id']}/submit/", {"approver_ids": [manager_user.id]}, format="json")
    assert r.status_code == 400
    # approbateur invalide (demandeur) rejeté
    r = manager_client.post(f"/api/v1/changes/{c['id']}/submit/", {"approver_ids": [requester_user.id]}, format="json")
    assert r.status_code == 400
    # soumission valide
    r = manager_client.post(f"/api/v1/changes/{c['id']}/submit/", {"approver_ids": [admin_user.id]}, format="json")
    assert r.status_code == 200 and r.data["status"] == "pending_approval"
    # double décision impossible
    r = admin_client.post(f"/api/v1/changes/{c['id']}/decide/", {"decision": "approved"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "approved"
    r = admin_client.post(f"/api/v1/changes/{c['id']}/decide/", {"decision": "rejected"}, format="json")
    assert r.status_code == 400
