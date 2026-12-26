from datetime import date
from email.message import EmailMessage
from unittest.mock import patch

import pytest
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.tickets.models import (
    InboundEmail,
    InboundEmailConfig,
    Ticket,
    TicketAttachment,
    TicketHistory,
)
from apps.tickets.tasks import poll_inbound_email
from tests.conftest import auth_client


@pytest.fixture
def manager_client(manager_user):
    return auth_client(manager_user)


@pytest.fixture(autouse=True)
def _sync_email_task(monkeypatch):
    """Exécute send_email_task de façon synchrone (la stack de test n'a pas toujours Celery eager)."""
    from apps.notifications.tasks import send_email_task

    monkeypatch.setattr(
        send_email_task, "delay",
        lambda subject, message, recipient_list: send_email_task(subject, message, recipient_list),
    )


def _webhook(client, token, payload):
    return client.post("/api/v1/inbound/email/", payload, format="json", HTTP_X_INBOUND_TOKEN=token)


def _raw_email(sender, subject, body, message_id, attachment=None):
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = "support@helpdesk.local"
    msg["Subject"] = subject
    msg["Message-ID"] = message_id
    msg.set_content(body)
    if attachment:
        filename, content, maintype, subtype = attachment
        msg.add_attachment(content, maintype=maintype, subtype=subtype, filename=filename)
    return bytes(msg)


@pytest.mark.django_db
def test_inbound_email_webhook_creates_ticket_and_replies(
    manager_client, agent_client, requester_client, requester_user, category, sla_policies,
):
    mail.outbox.clear()
    cfg = manager_client.get("/api/v1/inbound/config/")
    assert cfg.status_code == 200
    token = cfg.data["webhook_token"]
    assert cfg.data["address"] and cfg.data["webhook_url"] == "/api/v1/inbound/email/"

    # Permissions : seuls les gestionnaires de paramètres configurent / consultent le journal.
    assert requester_client.get("/api/v1/inbound/config/").status_code == 403
    assert requester_client.get("/api/v1/inbound/emails/").status_code == 403
    assert agent_client.get("/api/v1/inbound/config/").status_code == 403
    assert agent_client.patch("/api/v1/inbound/config/", {"address": "x@y.test"}, format="json").status_code == 403

    # Webhook : jeton obligatoire.
    payload = {
        "from_email": requester_user.email,
        "from_name": "Req Test",
        "subject": "Connexion VPN impossible",
        "body": "Je ne peux plus me connecter au VPN depuis ce matin.",
        "message_id": "<msg-1@test.local>",
    }
    assert manager_client.post("/api/v1/inbound/email/", payload, format="json").status_code == 403
    assert _webhook(manager_client, "mauvais-jeton", payload).status_code == 403

    r = _webhook(manager_client, token, payload)
    assert r.status_code == 201, r.data
    assert r.data["action"] == "ticket_created" and r.data["duplicate"] is False
    ticket_id = r.data["ticket_id"]
    ticket = Ticket.objects.get(pk=ticket_id)
    assert ticket.number == r.data["ticket_number"]
    assert ticket.source == "email" and ticket.status == "new"
    assert ticket.requester_id == requester_user.id
    assert ticket.title == "Connexion VPN impossible"
    assert ticket.sla_policy_id  # SLA appliqué à la création
    assert TicketHistory.objects.filter(ticket=ticket, action="email_received").exists()
    assert AuditLog.objects.filter(action="ticket.created_from_email", entity_id=ticket.number).exists()
    record = InboundEmail.objects.get(message_id="<msg-1@test.local>")
    assert record.action == "ticket_created" and record.ticket_id == ticket.id

    # Email de confirmation envoyé au demandeur, avec le numéro dans l'objet.
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [requester_user.email]
    assert f"[{ticket.number}]" in mail.outbox[0].subject
    assert f"/tickets/{ticket.id}" in mail.outbox[0].body

    # Déduplication par Message-ID.
    again = _webhook(manager_client, token, payload)
    assert again.status_code == 200 and again.data["duplicate"] is True
    assert Ticket.objects.count() == 1

    # Réponse du demandeur -> commentaire public (pas de nouveau ticket).
    reply = _webhook(manager_client, token, {
        "from_email": requester_user.email,
        "subject": f"Re: [{ticket.number}] Connexion VPN impossible",
        "body": "> Mon message initial\nToujours bloqué, merci de votre aide.",
        "message_id": "<msg-2@test.local>",
    })
    assert reply.status_code == 200, reply.data
    assert reply.data["action"] == "comment_added" and reply.data["ticket_id"] == ticket.id
    comment = ticket.comments.get()
    assert comment.author_id == requester_user.id and comment.is_internal is False
    assert "Toujours bloqué" in comment.body and "> Mon message" not in comment.body
    assert Ticket.objects.count() == 1

    # Réponse identifiée uniquement par le corps (citation) et objet sans numéro.
    reply_body = _webhook(manager_client, token, {
        "from_email": requester_user.email,
        "subject": "Sans référence dans l'objet",
        "body": f"Complément d'information pour le ticket {ticket.number} : écran bleu au démarrage.",
        "message_id": "<msg-3@test.local>",
    })
    assert reply_body.status_code == 200 and reply_body.data["action"] == "comment_added"
    assert ticket.comments.count() == 2

    # Expéditeur inconnu sur un ticket existant : ignoré (pas de commentaire ajouté).
    stranger = _webhook(manager_client, token, {
        "from_email": "inconnu@ext.test", "subject": f"Re: [{ticket.number}]", "body": "Piraterie",
        "message_id": "<msg-4@test.local>",
    })
    assert stranger.status_code == 200 and stranger.data["action"] == "ignored"
    assert ticket.comments.count() == 2

    # Message automatique ignoré.
    auto = _webhook(manager_client, token, {
        "from_email": requester_user.email, "subject": "Absence du bureau",
        "body": "Je suis absent jusqu'à lundi.", "message_id": "<msg-5@test.local>",
        "auto_submitted": "auto-replied",
    })
    assert auto.data["action"] == "ignored" and Ticket.objects.count() == 1

    # Expéditeur externe inconnu -> compte demandeur créé automatiquement + ticket.
    new_sender = _webhook(manager_client, token, {
        "from_email": "Nouveau.Collaborateur@Ext.Test", "from_name": "Nouveau Collaborateur",
        "subject": "Demande d'accès messagerie", "body": "Merci de créer ma boîte mail pour mon arrivée.",
        "message_id": "<msg-6@ext.test>",
    })
    assert new_sender.status_code == 201, new_sender.data
    user = User.objects.get(email="nouveau.collaborateur@ext.test")
    assert user.role == "requester" and user.first_name == "Nouveau" and user.last_name == "Collaborateur"
    assert not user.has_usable_password()
    ext_ticket = Ticket.objects.get(pk=new_sender.data["ticket_id"])
    assert ext_ticket.requester_id == user.id and ext_ticket.type == "request"
    assert AuditLog.objects.filter(action="user.created_from_email", entity_id=user.email).exists()

    # Journal des emails entrants.
    logs = manager_client.get("/api/v1/inbound/emails/")
    assert logs.status_code == 200 and len(logs.data) >= 6
    created_log = next(x for x in logs.data if x["message_id"] == "<msg-1@test.local>")
    assert created_log["ticket"]["number"] == ticket.number and created_log["action"] == "ticket_created"


@pytest.mark.django_db
def test_inbound_email_raw_mime_attachments_and_resolution_reopen(
    manager_client, requester_user, category, sla_policies, settings,
):
    mail.outbox.clear()
    settings.MEDIA_ROOT = "/tmp/opencode/test_inbound_media"
    token = manager_client.get("/api/v1/inbound/config/").data["webhook_token"]
    raw = _raw_email(
        f"Req Test <{requester_user.email}>",
        "Demande d'installation logiciel",
        "Bonjour,\nMerci d'installer le logiciel sur mon poste.\nCordialement",
        "<mime-1@test.local>",
        attachment=("journal.txt", b"log trace", "text", "plain"),
    )
    anon = APIClient()
    assert anon.post("/api/v1/inbound/email/", raw, content_type="message/rfc822").status_code == 403
    r = anon.post("/api/v1/inbound/email/", raw, content_type="message/rfc822", HTTP_X_INBOUND_TOKEN=token)
    assert r.status_code == 201, r.data
    ticket = Ticket.objects.get(pk=r.data["ticket_id"])
    assert ticket.source == "email" and ticket.type == "request"
    assert ticket.requester_id == requester_user.id
    assert ticket.title == "Demande d'installation logiciel"
    atts = list(TicketAttachment.objects.filter(ticket=ticket))
    assert len(atts) == 1 and atts[0].filename == "journal.txt" and atts[0].uploaded_by_id == requester_user.id
    assert atts[0].size == len(b"log trace")
    assert TicketHistory.objects.filter(ticket=ticket, action="attachment_added").exists()

    # Pièce jointe non autorisée (.exe) ignorée, le commentaire reste créé.
    raw_reply = _raw_email(
        requester_user.email,
        f"Re: [{ticket.number}] Demande d'installation logiciel",
        "Voici le journal.\n> citation ignorée",
        "<mime-2@test.local>",
        attachment=("virus.exe", b"MZ...", "application", "octet-stream"),
    )
    r = anon.post("/api/v1/inbound/email/", raw_reply, content_type="message/rfc822", HTTP_X_INBOUND_TOKEN=token)
    assert r.status_code == 200 and r.data["action"] == "comment_added", r.data
    assert ticket.comments.count() == 1 and TicketAttachment.objects.filter(ticket=ticket).count() == 1

    # Réponse sur ticket résolu -> réouverture automatique par le demandeur.
    ticket.status = "resolved"
    ticket.resolved_at = ticket.created_at
    ticket.save(update_fields=["status", "resolved_at"])
    rr = _webhook(manager_client, token, {
        "from_email": requester_user.email,
        "subject": f"Re: [{ticket.number}] Toujours en panne",
        "body": "Le problème est revenu ce matin.",
        "message_id": "<mime-3@test.local>",
    })
    assert rr.status_code == 200 and rr.data["action"] == "comment_added"
    ticket.refresh_from_db()
    assert ticket.status == "open" and ticket.reopened_count == 1
    assert ticket.comments.count() == 2


@pytest.mark.django_db
def test_inbound_email_config_validation_domains_and_test_connection(
    manager_client, requester_client, agent_client, admin_user,
):
    # Validation des champs de configuration.
    bad = manager_client.patch("/api/v1/inbound/config/", {"address": "pas-un-email"}, format="json")
    assert bad.status_code == 400 and "address" in bad.data
    bad = manager_client.patch("/api/v1/inbound/config/", {"imap_port": 99999}, format="json")
    assert bad.status_code == 400 and "imap_port" in bad.data
    bad = manager_client.patch("/api/v1/inbound/config/", {"allowed_domains": ["pas un domaine!"]}, format="json")
    assert bad.status_code == 400 and "allowed_domains" in bad.data

    old_token = manager_client.get("/api/v1/inbound/config/").data["webhook_token"]
    upd = manager_client.patch("/api/v1/inbound/config/", {
        "address": "support@helpdesk.test",
        "allowed_domains": "corp.test, helpdesk.test",
        "imap_host": "imap.test.local", "imap_port": 993, "imap_user": "support@helpdesk.test",
        "imap_password": "secret", "imap_ssl": True, "imap_folder": "INBOX", "polling_enabled": True,
        "regenerate_token": True,
    }, format="json")
    assert upd.status_code == 200, upd.data
    assert upd.data["address"] == "support@helpdesk.test"
    assert upd.data["allowed_domains"] == "corp.test,helpdesk.test"
    assert upd.data["imap_password_set"] is True and upd.data["imap_configured"] is True
    assert upd.data["webhook_token"] != old_token
    token = upd.data["webhook_token"]
    assert AuditLog.objects.filter(action="inbound_email.config_updated").exists()

    # Domaine non autorisé refusé, domaine autorisé accepté.
    blocked = _webhook(manager_client, token, {
        "from_email": "alice@other.test", "subject": "Test domaine", "body": "Message bloqué par domaine",
        "message_id": "<dom-1@other.test>",
    })
    assert blocked.status_code == 200 and blocked.data["action"] == "ignored"
    assert "Domaine" in blocked.data["message"] and Ticket.objects.count() == 0
    allowed = _webhook(manager_client, token, {
        "from_email": "bob@corp.test", "from_name": "Bob Corp", "subject": "Ticket autorisé",
        "body": "Un message depuis le domaine autorisé.", "message_id": "<dom-2@corp.test>",
    })
    assert allowed.status_code == 201 and allowed.data["action"] == "ticket_created"
    assert User.objects.filter(email="bob@corp.test", role="requester").exists()

    # Boucle : message provenant de l'adresse de réception du helpdesk.
    loop = _webhook(manager_client, token, {
        "from_email": "support@helpdesk.test", "subject": "Boucle", "body": "Message boucle",
        "message_id": "<loop@helpdesk.test>",
    })
    assert loop.data["action"] == "ignored" and "anti-boucle" in loop.data["message"]

    # Payload incomplet refusé.
    assert _webhook(manager_client, token, {"subject": "sans corps"}).status_code == 400

    # Test de connexion IMAP (échec puis succès simulés).
    class FailingIMAP:
        def __init__(self, *a, **k):
            raise OSError("connexion refusée")

    with patch("apps.tickets.tasks.imaplib.IMAP4_SSL", FailingIMAP):
        res = manager_client.post("/api/v1/inbound/config/test/", {}, format="json")
        assert res.status_code == 200 and res.data["ok"] is False and "connexion refusée" in res.data["error"]
    assert InboundEmailConfig.load().last_error

    class OkIMAP:
        def login(self, user, pwd):
            return ("OK", [b"ok"])

        def select(self, folder, readonly=False):
            return ("OK", [b"1"])

        def logout(self):
            return ("BYE", [])

    with patch("apps.tickets.tasks.imaplib.IMAP4_SSL", lambda *a, **k: OkIMAP()):
        res = manager_client.post("/api/v1/inbound/config/test/", {}, format="json")
        assert res.status_code == 200 and res.data["ok"] is True and res.data["error"] == ""

    # Demandeur / agent sans settings.manage ne testent pas la connexion.
    assert requester_client.post("/api/v1/inbound/config/test/", {}, format="json").status_code == 403
    assert agent_client.post("/api/v1/inbound/config/test/", {}, format="json").status_code == 403


@pytest.mark.django_db
def test_poll_inbound_email_imap_task(manager_client, requester_user, category, sla_policies, settings):
    mail.outbox.clear()
    settings.MEDIA_ROOT = "/tmp/opencode/test_inbound_media"
    upd = manager_client.patch("/api/v1/inbound/config/", {
        "address": "support@helpdesk.test", "allowed_domains": "",
        "imap_host": "imap.test.local", "imap_port": 993, "imap_user": "support@helpdesk.test",
        "imap_password": "secret", "imap_ssl": True, "imap_folder": "INBOX", "polling_enabled": True,
    }, format="json")
    assert upd.status_code == 200

    message_1 = _raw_email(
        requester_user.email, "Panne imprimante étage 2", "L'imprimante n'imprime plus rien.",
        "<imap-1@test.local>",
    )
    message_2 = _raw_email(
        requester_user.email, "Réponse automatique", "Absent du bureau.",
        "<imap-2@test.local>",
    )
    raw_by_id = {"1": message_1, "2": message_2}

    class FakeIMAP:
        instances = []

        def __init__(self, host, port, timeout=30):
            self.host, self.port, self.timeout = host, port, timeout
            self.logged = None
            self.selected = None
            self.stored = []
            self.closed = False
            FakeIMAP.instances.append(self)

        def login(self, user, pwd):
            self.logged = (user, pwd)
            return ("OK", [b"logged in"])

        def select(self, folder, readonly=False):
            self.selected = (folder, readonly)
            return ("OK", [b"2"])

        def search(self, charset, criterion):
            assert criterion == "ALL"
            return ("OK", [b"1 2"])

        def fetch(self, msg_id, spec):
            raw = raw_by_id[msg_id]
            return ("OK", [(b"1 (RFC822 {%d}" % len(raw), raw), b")"])

        def store(self, msg_id, flags, value):
            self.stored.append((msg_id, flags, value))
            return ("OK", [value])

        def logout(self):
            self.closed = True
            return ("BYE", [])

    with patch("apps.tickets.tasks.imaplib.IMAP4_SSL", FakeIMAP):
        result = poll_inbound_email()

    assert result["status"] == "ok" and result["checked"] == 2
    assert result["created"] == 1 and result["ignored"] == 1 and result["failed"] == 0
    ticket = Ticket.objects.get(title="Panne imprimante étage 2")
    assert ticket.source == "email" and ticket.requester_id == requester_user.id
    conn = FakeIMAP.instances[0]
    assert (conn.host, conn.port) == ("imap.test.local", 993)
    assert conn.logged == ("support@helpdesk.test", "secret")
    assert conn.selected == ("INBOX", False)
    assert [s[0] for s in conn.stored] == ["1", "2"]
    assert all(s[2] == "\\Seen" for s in conn.stored)
    assert conn.closed is True
    cfg = InboundEmailConfig.load()
    assert cfg.last_polled_at is not None and cfg.last_error == ""
    assert any(f"[{ticket.number}]" in m.subject for m in mail.outbox)

    # Relève suivante : boîte vide.
    class EmptyIMAP(FakeIMAP):
        def search(self, charset, criterion):
            return ("OK", [b""])

    with patch("apps.tickets.tasks.imaplib.IMAP4_SSL", EmptyIMAP):
        assert poll_inbound_email()["checked"] == 0

    # Relevé désactivé : aucun appel IMAP.
    manager_client.patch("/api/v1/inbound/config/", {"polling_enabled": False}, format="json")
    with patch("apps.tickets.tasks.imaplib.IMAP4_SSL", side_effect=AssertionError("ne doit pas être appelé")):
        assert poll_inbound_email()["status"] == "disabled"

    # Relevés concurrents : le verrou empêche un second relevé de démarrer.
    manager_client.patch("/api/v1/inbound/config/", {"polling_enabled": True}, format="json")
    from django.core.cache import cache as django_cache
    from apps.tickets.tasks import POLL_LOCK_KEY

    django_cache.add(POLL_LOCK_KEY, "autre-worker", timeout=60)
    with patch("apps.tickets.tasks.imaplib.IMAP4_SSL", side_effect=AssertionError("ne doit pas être appelé")):
        assert poll_inbound_email()["status"] == "locked"
    django_cache.delete(POLL_LOCK_KEY)

    # Erreur IMAP remontée dans la configuration.

    class BrokenIMAP(FakeIMAP):
        def search(self, charset, criterion):
            raise OSError("serveur indisponible")

    with patch("apps.tickets.tasks.imaplib.IMAP4_SSL", BrokenIMAP):
        err = poll_inbound_email()
    assert err["status"] == "error" and "serveur indisponible" in err["error"]
    assert "serveur indisponible" in InboundEmailConfig.load().last_error
