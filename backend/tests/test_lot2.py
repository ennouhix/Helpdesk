import pytest

from apps.accounts.models import User
from apps.catalog.models import Service, ServiceCategory
from apps.notifications.models import Notification
from apps.tickets.models import Ticket, TicketHistory
from tests.conftest import PASSWORD, auth_client


@pytest.fixture
def manager_client(manager_user):
    return auth_client(manager_user)


def _create_service(manager_client, category, team, ticket_category, **extra):
    category_id = category["id"] if isinstance(category, dict) else category.id
    payload = {
        "name": "Demande d'accès VPN",
        "category": category_id,
        "description": "Accès distant sécurisé",
        "instructions": "Munissez-vous du numéro de poste",
        "is_active": True,
        "is_public": True,
        "requires_approval": True,
        "default_team": team.id,
        "default_category": ticket_category.id,
        "default_priority": "high",
        "estimated_delivery_days": 2,
        "fields": [
            {"key": "logiciel", "label": "Logiciel concerné", "field_type": "select", "required": True, "options": ["VPN", "Messagerie"]},
            {"key": "poste", "label": "Numéro de poste", "field_type": "number", "required": False},
            {"key": "urgence_metier", "label": "Urgence métier", "field_type": "checkbox", "required": False},
            {"key": "email_contact", "label": "Email de contact", "field_type": "email", "required": True},
        ],
    }
    payload.update(extra)
    r = manager_client.post("/api/v1/catalog/services/", payload, format="json")
    assert r.status_code == 201, r.data
    return r.data


@pytest.fixture
def catalog_category(manager_client):
    r = manager_client.post("/api/v1/catalog/categories/", {
        "name": "Accès & comptes", "description": "Accès aux applications", "order": 1,
    }, format="json")
    assert r.status_code == 201, r.data
    return r.data


@pytest.mark.django_db
def test_catalog_crud_and_permissions(manager_client, agent_client, requester_client, category, team, catalog_category):
    svc = _create_service(manager_client, catalog_category, team, category)
    assert svc["slug"] == "demande-dacces-vpn"
    assert len(svc["fields"]) == 4
    assert svc["default_team"] == team.id

    # Un agent peut consulter le catalogue mais pas le modifier.
    assert agent_client.get("/api/v1/catalog/services/").data["count"] == 1
    assert agent_client.post("/api/v1/catalog/services/", {"name": "Interdit"}, format="json").status_code == 403
    # Un demandeur peut consulter les services publics, pas modifier.
    assert requester_client.get("/api/v1/catalog/services/").data["count"] == 1
    assert requester_client.post("/api/v1/catalog/categories/", {"name": "Interdit"}, format="json").status_code == 403
    assert requester_client.get("/api/v1/catalog/categories/").data["count"] == 1

    # Mise à jour de service : champs synchronisés.
    r = manager_client.patch(f"/api/v1/catalog/services/{svc['id']}/", {
        "name": "Demande d'accès VPN sécurisé",
        "fields": [
            {"key": "logiciel", "label": "Logiciel", "field_type": "text", "required": True},
            {"key": "motif", "label": "Motif", "field_type": "textarea", "required": False},
        ],
    }, format="json")
    assert r.status_code == 200, r.data
    assert sorted(f["key"] for f in r.data["fields"]) == ["logiciel", "motif"]

    # Service privé/inactif : masqué au demandeur, visible par l'agent, modifiable par le manager.
    private = _create_service(
        manager_client, catalog_category, team, category,
        name="Service interne", is_public=False, requires_approval=False, fields=[],
    )
    inactive = _create_service(
        manager_client, catalog_category, team, category,
        name="Service retiré", is_active=False, fields=[],
    )
    req_ids = {s["id"] for s in requester_client.get("/api/v1/catalog/services/").data["results"]}
    assert svc["id"] in req_ids and private["id"] not in req_ids and inactive["id"] not in req_ids
    agent_ids = {s["id"] for s in agent_client.get("/api/v1/catalog/services/").data["results"]}
    assert private["id"] in agent_ids and inactive["id"] not in agent_ids
    manager_ids = {s["id"] for s in manager_client.get("/api/v1/catalog/services/").data["results"]}
    assert inactive["id"] in manager_ids

    # Validation du formulaire
    bad = manager_client.post("/api/v1/catalog/services/", {
        "name": "Service invalide",
        "fields": [{"key": "choix", "label": "Choix", "field_type": "select", "options": []}],
    }, format="json")
    assert bad.status_code == 400

    # Catégorie utilisée non supprimable ; service utilisé non supprimable plus bas.
    assert manager_client.delete(f"/api/v1/catalog/categories/{catalog_category['id']}/").status_code == 400


@pytest.mark.django_db
def test_service_request_requires_approval_flow(
    manager_client, requester_client, agent_client, requester_user, manager_user, agent_user,
    category, team, catalog_category, sla_policies,
):
    svc = _create_service(manager_client, catalog_category, team, category)

    # Champ obligatoire manquant / select invalide / email invalide
    base_payload = {"title": "Accès VPN", "description": "Besoin d'un accès distant", "service": svc["id"]}
    r = requester_client.post("/api/v1/tickets/", {**base_payload, "service_data": {"logiciel": "VPN"}}, format="json")
    assert r.status_code == 400
    r = requester_client.post("/api/v1/tickets/", {
        **base_payload,
        "service_data": {"logiciel": "Inconnu", "email_contact": "bad-email"},
    }, format="json")
    assert r.status_code == 400
    r = requester_client.post("/api/v1/tickets/", {
        **base_payload,
        "service_data": {"logiciel": "VPN", "email_contact": "pasunemail"},
    }, format="json")
    assert r.status_code == 400

    r = requester_client.post("/api/v1/tickets/", {
        **base_payload,
        "type": "incident",  # forcé en request par le service
        "service_data": {
            "logiciel": "VPN", "poste": "42", "urgence_metier": True,
            "email_contact": "req@test.local", "champ_inconnu": "ignoré",
        },
    }, format="json")
    assert r.status_code == 201, r.data
    ticket = r.data
    assert ticket["type"] == "request"
    assert ticket["service"] == svc["id"] and ticket["service_name"] == "Demande d'accès VPN"
    assert ticket["approval_status"] == "pending"
    assert ticket["service_data"] == {
        "logiciel": "VPN", "poste": 42, "urgence_metier": True, "email_contact": "req@test.local",
    }
    assert ticket["priority"] == "high"
    assert ticket["team"] == team.id and ticket["category"] == category.id
    assert ticket["service_fields"] and {f["key"] for f in ticket["service_fields"]} == {
        "logiciel", "poste", "urgence_metier", "email_contact",
    }
    assert any(h["action"] == "approval_requested" for h in ticket["history"])
    assert Notification.objects.filter(user=manager_user, kind="approval").exists()

    # Transition bloquée tant que l'approbation est en attente (même pour un agent).
    t_id = ticket["id"]
    r = agent_client.post(f"/api/v1/tickets/{t_id}/transition/", {"status": "in_progress"}, format="json")
    assert r.status_code == 400

    # Le demandeur ne peut pas approuver.
    assert requester_client.post(f"/api/v1/tickets/{t_id}/approve/", {}, format="json").status_code == 403
    # Un agent sans permission service.approve ne peut pas approuver.
    r = agent_client.post(f"/api/v1/tickets/{t_id}/approve/", {}, format="json")
    assert r.status_code == 403

    # Rejet sans motif refusé.
    assert manager_client.post(f"/api/v1/tickets/{t_id}/reject/", {}, format="json").status_code == 400
    # Approbation par le responsable support.
    r = manager_client.post(f"/api/v1/tickets/{t_id}/approve/", {"note": "Validé par le responsable"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["approval_status"] == "approved"
    assert r.data["approval_note"] == "Validé par le responsable"
    assert r.data["approved_by_name"]
    assert TicketHistory.objects.filter(ticket_id=t_id, action="service_approved").exists()
    assert Notification.objects.filter(user=requester_user, kind="approval", title="Demande de service approuvée").exists()
    # Décision idempotente impossible.
    assert manager_client.post(f"/api/v1/tickets/{t_id}/approve/", {}, format="json").status_code == 400

    # Une fois approuvée, l'agent peut prendre en charge.
    r = agent_client.post(f"/api/v1/tickets/{t_id}/transition/", {"status": "in_progress"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "in_progress"


@pytest.mark.django_db
def test_service_request_rejection_and_automatic_service(
    manager_client, requester_client, agent_client, requester_user, manager_user,
    team, catalog_category, category, sla_policies,
):
    svc = _create_service(manager_client, catalog_category, team, category)
    r = requester_client.post("/api/v1/tickets/", {
        "title": "Accès VPN refusé", "description": "Demande hors périmètre",
        "service": svc["id"],
        "service_data": {"logiciel": "VPN", "email_contact": "req@test.local"},
    }, format="json")
    assert r.status_code == 201, r.data
    t_id = r.data["id"]
    r = manager_client.post(f"/api/v1/tickets/{t_id}/reject/", {"note": "Matériel non conforme"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["approval_status"] == "rejected"
    assert r.data["status"] == "closed"
    assert r.data["approval_note"] == "Matériel non conforme"
    assert Notification.objects.filter(user=requester_user, kind="approval", title="Demande de service refusée").exists()

    # Service sans validation : la demande est traitée directement.
    svc2 = _create_service(
        manager_client, catalog_category, team, category,
        name="Réinitialisation de mot de passe", requires_approval=False, default_priority="normal",
        fields=[{"key": "compte", "label": "Compte concerné", "field_type": "text", "required": True}],
    )
    r = requester_client.post("/api/v1/tickets/", {
        "title": "Réinitialisation", "description": "Mot de passe oublié",
        "service": svc2["id"], "service_data": {"compte": "jdupont"},
    }, format="json")
    assert r.status_code == 201, r.data
    assert r.data["approval_status"] == "none" and r.data["status"] == "new"
    assert r.data["priority"] == "normal"
    r = agent_client.post(f"/api/v1/tickets/{r.data['id']}/transition/", {"status": "in_progress"}, format="json")
    assert r.status_code == 200

    # Un demandeur ne peut pas viser un service privé.
    private = _create_service(
        manager_client, catalog_category, team, category,
        name="Service interne privé", is_public=False, requires_approval=False, fields=[],
    )
    r = requester_client.post("/api/v1/tickets/", {
        "title": "Tentative", "description": "Service privé", "service": private["id"],
    }, format="json")
    assert r.status_code == 400
    # Un agent peut en revanche créer une demande sur un service interne actif.
    r = agent_client.post("/api/v1/tickets/", {
        "title": "Demande interne", "description": "Créée par un agent", "service": private["id"],
    }, format="json")
    assert r.status_code == 201, r.data

    # Service utilisé par des tickets : suppression refusée (désactivation possible).
    assert manager_client.delete(f"/api/v1/catalog/services/{svc['id']}/").status_code == 400
    r = manager_client.patch(f"/api/v1/catalog/services/{svc['id']}/", {"is_active": False}, format="json")
    assert r.status_code == 200 and r.data["is_active"] is False


@pytest.mark.django_db
def test_service_request_filter_and_search(manager_client, requester_client, team, catalog_category, category, sla_policies):
    svc = _create_service(
        manager_client, catalog_category, team, category,
        name="Service filtre", requires_approval=True,
        fields=[{"key": "detail", "label": "Détail", "field_type": "text", "required": False}],
    )
    r = requester_client.post("/api/v1/tickets/", {
        "title": "Demande à approuver", "description": "Contenu filtre", "service": svc["id"], "service_data": {},
    }, format="json")
    tid = r.data["id"]
    r = manager_client.get("/api/v1/tickets/", {"pending_approval": 1})
    assert r.status_code == 200 and any(t["id"] == tid for t in r.data["results"])
    r = manager_client.get("/api/v1/tickets/", {"service": svc["id"], "approval_status": "pending"})
    assert r.status_code == 200 and r.data["count"] == 1
    r = manager_client.get("/api/v1/tickets/", {"pending_approval": 1, "exclude_merged": 1})
    row = next(t for t in r.data["results"] if t["id"] == tid)
    assert row["approval_status"] == "pending" and row["service_name"] == "Service filtre"
    # Le demandeur ne voit que ses propres tickets, avec le service exposé.
    own = requester_client.get(f"/api/v1/tickets/{tid}/")
    assert own.status_code == 200 and own.data["service_name"] == "Service filtre"
