"""Tâches Celery : relève de la boîte email entrante (IMAP) et création de tickets."""
import logging
import uuid

import imaplib
from celery import shared_task
from django.core.cache import cache
from django.utils import timezone

from apps.tickets import inbound_email
from apps.tickets.models import InboundEmailConfig

logger = logging.getLogger(__name__)


def _connect(config):
    if config.imap_ssl:
        conn = imaplib.IMAP4_SSL(config.imap_host, int(config.imap_port or 993), timeout=30)
    else:
        conn = imaplib.IMAP4(config.imap_host, int(config.imap_port or 143), timeout=30)
    conn.login(config.imap_user, config.imap_password)
    status, _ = conn.select(config.imap_folder or "INBOX", readonly=False)
    if status != "OK":
        try:
            conn.logout()
        except Exception:
            pass
        raise RuntimeError(f"Dossier IMAP introuvable : {config.imap_folder or 'INBOX'}")
    return conn


def test_connection(config):
    """Teste la connexion IMAP et l'accès au dossier. Retourne (ok, message)."""
    if not config.imap_host or not config.imap_user:
        return False, "Renseignez le serveur IMAP et l'utilisateur."
    try:
        conn = _connect(config)
    except Exception as exc:
        return False, str(exc)
    try:
        conn.logout()
    except Exception:
        pass
    return True, ""


def _fetch_messages(conn):
    """Récupère tous les messages du dossier dédié.

    On ne filtre pas sur UNSEEN : si l'utilisateur ouvre l'email dans sa messagerie
    avant la relève, il devient « lu » et serait sinon ignoré. La déduplication par
    Message-ID (`InboundEmail`) garantit qu'un message n'est traité qu'une seule fois.
    """
    status, data = conn.search(None, "ALL")
    if status != "OK":
        raise RuntimeError(f"Recherche IMAP refusée ({status}).")
    raw_ids = data[0] if data else b""
    if isinstance(raw_ids, bytes):
        raw_ids = raw_ids.decode()
    ids = [i for i in str(raw_ids).split() if i]
    messages = []
    for message_id in ids:
        typ, msg_data = conn.fetch(message_id, "(RFC822)")
        if typ != "OK" or not msg_data:
            continue
        raw = None
        for item in msg_data:
            if isinstance(item, tuple) and len(item) > 1 and isinstance(item[1], (bytes, bytearray)):
                raw = bytes(item[1])
                break
        if raw:
            messages.append((message_id, raw))
    return messages


POLL_LOCK_KEY = "inbound_email:poll:lock"
POLL_LOCK_TIMEOUT = 600


@shared_task
def poll_inbound_email():
    config = InboundEmailConfig.load()
    if not config.polling_enabled or not config.imap_host or not config.imap_user:
        return {"status": "disabled", "checked": 0, "created": 0, "commented": 0, "ignored": 0, "failed": 0}
    # Verrou distribué : un relevé long (boîte volumineuse) ne doit jamais chevaucher
    # le relevé suivant, sinon les mêmes messages sont traités deux fois.
    lock_token = uuid.uuid4().hex
    if not cache.add(POLL_LOCK_KEY, lock_token, timeout=POLL_LOCK_TIMEOUT):
        return {"status": "locked", "checked": 0, "created": 0, "commented": 0, "ignored": 0, "failed": 0}
    summary = {"status": "ok", "checked": 0, "created": 0, "commented": 0, "ignored": 0, "failed": 0}
    conn = None
    try:
        conn = _connect(config)
        messages = _fetch_messages(conn)
        summary["checked"] = len(messages)
        for message_id, raw in messages:
            data = inbound_email.parse_raw_email(raw)
            record, duplicate = inbound_email.ingest_email(data, raw=raw)
            if not duplicate:
                if record.action == "ticket_created":
                    summary["created"] += 1
                elif record.action == "comment_added":
                    summary["commented"] += 1
                elif record.action == "failed":
                    summary["failed"] += 1
                else:
                    summary["ignored"] += 1
            try:
                conn.store(message_id, "+FLAGS", "\\Seen")
            except Exception as exc:
                logger.warning("Impossible de marquer le message IMAP %s comme lu : %s", message_id, exc)
        config.last_polled_at = timezone.now()
        config.last_error = ""
        config.save(update_fields=["last_polled_at", "last_error", "updated_at"])
    except Exception as exc:
        logger.warning("Relevé IMAP en échec : %s", exc)
        config.last_polled_at = timezone.now()
        config.last_error = str(exc)[:2000]
        config.save(update_fields=["last_polled_at", "last_error", "updated_at"])
        summary["status"] = "error"
        summary["error"] = str(exc)
    finally:
        if conn is not None:
            try:
                conn.logout()
            except Exception:
                pass
        if cache.get(POLL_LOCK_KEY) == lock_token:
            cache.delete(POLL_LOCK_KEY)
    return summary
