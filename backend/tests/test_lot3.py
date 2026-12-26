from datetime import date, timedelta

import pytest
from django.core.cache import cache

from apps.assets.models import Asset, AssetAssignment, AssetHistory, AssetRelation
from apps.assets.tasks import notify_asset_expirations
from apps.audit.models import AuditLog
from apps.notifications.models import Notification
from apps.tickets import services as ticket_services
from tests.conftest import auth_client


@pytest.fixture
def manager_client(manager_user):
    return auth_client(manager_user)


def _asset(manager_client, name, **extra):
    payload = {"name": name, "asset_type": "server", **extra}
    r = manager_client.post("/api/v1/assets/", payload, format="json")
    assert r.status_code == 201, r.data
    return r.data


@pytest.mark.django_db
def test_asset_cmdb_relations_cycles_impact_and_audit(
    manager_client, agent_client, requester_client, requester_user, category, team, sla_policies,
):
    server = _asset(manager_client, "Serveur de base", criticality="critical", vendor="Dell")
    app = _asset(manager_client, "Application ERP", asset_type="software", criticality="high")
    worker = _asset(manager_client, "Worker de synchronisation", asset_type="other")
    assert server["asset_tag"].startswith("AST-") and server["criticality_label"] == "Critique" and server["vendor"] == "Dell"

    # Permissions : un agent consulte mais ne gère pas le CMDB ; un demandeur n'a pas accès au parc.
    assert agent_client.get("/api/v1/assets/").status_code == 200
    assert agent_client.get(f"/api/v1/assets/{server['id']}/relations/").status_code == 200
    assert agent_client.post(f"/api/v1/assets/{server['id']}/relations/", {
        "related_asset": app["id"], "relation_type": "depends_on",
    }, format="json").status_code == 403
    assert agent_client.post(f"/api/v1/assets/{server['id']}/status/", {"status": "maintenance"}, format="json").status_code == 403
    assert requester_client.get("/api/v1/assets/").status_code == 403

    # Validations : auto-référence, type invalide, cible inexistante.
    assert manager_client.post(f"/api/v1/assets/{server['id']}/relations/", {
        "related_asset": server["id"], "relation_type": "depends_on",
    }, format="json").status_code == 400
    assert manager_client.post(f"/api/v1/assets/{server['id']}/relations/", {
        "related_asset": app["id"], "relation_type": "invalide",
    }, format="json").status_code == 400
    assert manager_client.post(f"/api/v1/assets/{server['id']}/relations/", {
        "related_asset": 999999, "relation_type": "depends_on",
    }, format="json").status_code == 400

    # Chaîne : app dépend de server, worker dépend de app.
    r = manager_client.post(f"/api/v1/assets/{app['id']}/relations/", {
        "related_asset": server["id"], "relation_type": "depends_on", "note": "Cluster applicatif",
    }, format="json")
    assert r.status_code == 201, r.data
    rel_id = r.data["relations"][0]["id"]
    assert r.data["relation_count"] == 1 and r.data["relations"][0]["direction"] == "outgoing"
    r = manager_client.post(f"/api/v1/assets/{worker['id']}/relations/", {
        "related_asset": app["id"], "relation_type": "depends_on",
    }, format="json")
    assert r.status_code == 201, r.data
    # Doublon et cycle refusés.
    assert manager_client.post(f"/api/v1/assets/{app['id']}/relations/", {
        "related_asset": server["id"], "relation_type": "depends_on",
    }, format="json").status_code == 400
    r = manager_client.post(f"/api/v1/assets/{server['id']}/relations/", {
        "related_asset": worker["id"], "relation_type": "depends_on",
    }, format="json")
    assert r.status_code == 400 and "boucle" in str(r.data)

    # Le serveur voit la relation entrante.
    detail = manager_client.get(f"/api/v1/assets/{server['id']}/").data
    assert detail["relation_count"] == 1 and detail["relations"][0]["direction"] == "incoming"
    assert detail["relations"][0]["other_asset"]["id"] == app["id"]

    # Impact transitif + tickets ouverts des actifs impactés.
    ticket = ticket_services.create_ticket(
        requester=requester_user, title="ERP indisponible", description="Erreur 500 sur l'ERP",
        category=category, priority="high",
    )
    ticket.assets.add(worker["id"])
    r = manager_client.get(f"/api/v1/assets/{server['id']}/impact/")
    assert r.status_code == 200, r.data
    impacted = {a["id"]: a for a in r.data["impacted_assets"]}
    assert set(impacted) == {app["id"], worker["id"]}
    assert impacted[app["id"]]["depth"] == 1 and impacted[worker["id"]]["depth"] == 2
    assert impacted[worker["id"]]["path"] == [server["asset_tag"], app["asset_tag"], worker["asset_tag"]]
    assert r.data["impacted_asset_count"] == 2 and r.data["open_ticket_count"] == 1
    assert r.data["open_tickets"][0]["id"] == ticket.id
    # L'application impacte le worker uniquement.
    r = manager_client.get(f"/api/v1/assets/{app['id']}/impact/")
    assert {a["id"] for a in r.data["impacted_assets"]} == {worker["id"]}
    # Ticket clos : plus compté.
    ticket.status = "closed"
    ticket.save(update_fields=["status"])
    r = manager_client.get(f"/api/v1/assets/{server['id']}/impact/")
    assert r.data["open_ticket_count"] == 0

    # Suppression d'actif relié refusée.
    assert manager_client.delete(f"/api/v1/assets/{app['id']}/").status_code == 400
    # Suppression d'une relation puis plus d'impact.
    r = manager_client.delete(f"/api/v1/assets/{app['id']}/relations/{rel_id}/")
    assert r.status_code == 200 and r.data["relation_count"] == 1
    assert manager_client.delete(f"/api/v1/assets/{app['id']}/relations/{rel_id}/").status_code == 404
    r = manager_client.get(f"/api/v1/assets/{server['id']}/impact/")
    assert r.data["impacted_asset_count"] == 0

    assert AssetHistory.objects.filter(asset_id=app["id"], action="relation_added").exists()
    assert AssetHistory.objects.filter(asset_id=app["id"], action="relation_removed").exists()
    assert AuditLog.objects.filter(action="asset.relation_created", entity_id=app["asset_tag"]).exists()
    assert AuditLog.objects.filter(action="asset.relation_deleted", entity_id=app["asset_tag"]).exists()


@pytest.mark.django_db
def test_asset_lifecycle_rules_history_and_assignment(
    manager_client, requester_user, category, sla_policies,
):
    asset = _asset(manager_client, "PC portable", asset_type="computer", criticality="high", location="Bureau")
    aid = asset["id"]

    # Impossible de passer en service sans affectation.
    r = manager_client.post(f"/api/v1/assets/{aid}/status/", {"status": "in_use"}, format="json")
    assert r.status_code == 400
    assert manager_client.post(f"/api/v1/assets/{aid}/status/", {"status": "inconnu"}, format="json").status_code == 400
    assert manager_client.post(f"/api/v1/assets/{aid}/status/", {"status": "in_stock"}, format="json").status_code == 400

    r = manager_client.post(f"/api/v1/assets/{aid}/assign/", {"user_id": requester_user.id, "note": "Remise"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "in_use"

    ticket = ticket_services.create_ticket(
        requester=requester_user, title="PC en panne", description="Ne démarre plus", category=category,
    )
    ticket.assets.add(Asset.objects.get(pk=aid))
    # Retrait bloqué tant qu'un ticket est ouvert.
    r = manager_client.post(f"/api/v1/assets/{aid}/status/", {"status": "retired", "note": "Fin de vie"}, format="json")
    assert r.status_code == 400 and "ouvert" in str(r.data)
    # Maintenance autorisée (affectation conservée).
    r = manager_client.post(f"/api/v1/assets/{aid}/status/", {"status": "maintenance", "note": "Diagnostic"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "maintenance" and r.data["assigned_to"]["id"] == requester_user.id
    assert any("Diagnostic" in h["note"] for h in r.data["history"])

    # Retour en stock : désaffectation automatique et clôture de l'affectation active.
    r = manager_client.post(f"/api/v1/assets/{aid}/status/", {"status": "in_stock"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "in_stock" and r.data["assigned_to"] is None
    assert not AssetAssignment.objects.filter(asset_id=aid, unassigned_at__isnull=True).exists()
    assert any(h["action"] == "unassigned" for h in r.data["history"])

    # Réaffectation puis retrait une fois le ticket clos.
    assert manager_client.post(f"/api/v1/assets/{aid}/assign/", {"user_id": requester_user.id}, format="json").status_code == 200
    ticket.status = "closed"
    ticket.save(update_fields=["status"])
    r = manager_client.post(f"/api/v1/assets/{aid}/status/", {"status": "retired", "note": "Fin de vie"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["status"] == "retired" and r.data["retired_at"] and r.data["assigned_to"] is None
    assert AuditLog.objects.filter(action="asset.status_changed", entity_id=r.data["asset_tag"]).exists()

    # Affectation refusée sur un actif retiré ; statut non modifiable par PATCH direct.
    assert manager_client.post(f"/api/v1/assets/{aid}/assign/", {"user_id": requester_user.id}, format="json").status_code == 400
    r = manager_client.patch(f"/api/v1/assets/{aid}/", {"status": "in_stock"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "retired"
    # Restauration possible.
    r = manager_client.post(f"/api/v1/assets/{aid}/status/", {"status": "in_stock"}, format="json")
    assert r.status_code == 200 and r.data["status"] == "in_stock" and r.data["retired_at"] is None

    # Filtres d'échéance et de criticité.
    today = date.today()
    _asset(manager_client, "Licence proche", asset_type="software", license_expires=(today + timedelta(days=10)).isoformat())
    _asset(manager_client, "PC garantie proche", asset_type="computer", warranty_end=(today + timedelta(days=5)).isoformat())
    _asset(manager_client, "Licence lointaine", asset_type="software", license_expires=(today + timedelta(days=120)).isoformat())
    lic = manager_client.get("/api/v1/assets/", {"license_expiring": 1})
    names = {a["name"] for a in lic.data["results"]}
    assert "Licence proche" in names and "Licence lointaine" not in names
    war = manager_client.get("/api/v1/assets/", {"warranty_expiring": 1})
    assert {a["name"] for a in war.data["results"]} == {"PC garantie proche"}
    crit = manager_client.get("/api/v1/assets/", {"criticality": "high"})
    assert {a["name"] for a in crit.data["results"]} == {"PC portable"}


@pytest.mark.django_db
def test_asset_expiry_alerts_deduplicated(manager_client, manager_user, admin_user, agent_user):
    cache.clear()
    today = date.today()
    soon = _asset(
        manager_client, "Licence CRM", asset_type="software",
        license_expires=(today + timedelta(days=10)).isoformat(),
    )
    _asset(
        manager_client, "Serveur sauvegarde", asset_type="server",
        warranty_end=(today + timedelta(days=3)).isoformat(),
    )
    _asset(
        manager_client, "Licence future", asset_type="software",
        license_expires=(today + timedelta(days=90)).isoformat(),
    )
    retired = _asset(
        manager_client, "Ancien PC", asset_type="computer",
        license_expires=(today + timedelta(days=2)).isoformat(),
    )
    manager_client.post(f"/api/v1/assets/{retired['id']}/status/", {"status": "retired"}, format="json")

    first = notify_asset_expirations()
    assert first["notified"] == 2
    titles = list(Notification.objects.filter(kind="asset").values_list("title", flat=True))
    assert any(soon["asset_tag"] in t and "Licence" in t for t in titles)
    assert any("Garantie" in t and "AST-" in t for t in titles)
    assert not any("Ancien PC" in t for t in titles)
    assert Notification.objects.filter(user=manager_user, kind="asset").count() == 2
    assert Notification.objects.filter(user=admin_user, kind="asset").count() == 2

    # Deuxième exécution : aucune notification en double.
    second = notify_asset_expirations()
    assert second["notified"] == 0
    assert Notification.objects.filter(kind="asset").count() == 4
