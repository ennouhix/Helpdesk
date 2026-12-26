"""Email entrant : analyse MIME, identification de l'expéditeur et création de tickets / commentaires."""
import base64
import hashlib
import logging
import os
import re
import uuid
from email import message_from_bytes
from email.header import decode_header, make_header
from email.utils import parseaddr
from html.parser import HTMLParser

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.audit import services as audit
from apps.core.permissions import user_has_perm
from apps.notifications.tasks import send_email_task
from apps.tickets import services
from apps.tickets.models import (
    InboundEmail,
    InboundEmailConfig,
    Ticket,
    TicketAttachment,
)

logger = logging.getLogger(__name__)

TICKET_REF_RE = re.compile(r"\b(TK-\d+)\b", re.IGNORECASE)
AUTO_REPLY_SUBJECT_RE = re.compile(
    r"^(automatic reply|auto[m-]?reply|auto[m-]?response|réponse automatique|réponse absente|"
    r"out of office|absence du bureau|undeliverable|mail delivery (failed|subsystem))\b",
    re.IGNORECASE,
)
HTML_SKIP_TAGS = {"script", "style", "head"}
HTML_BREAK_TAGS = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"}


class _HTMLTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in HTML_SKIP_TAGS:
            self._skip += 1
        elif tag in HTML_BREAK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in HTML_SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
        elif tag in HTML_BREAK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)

    def text(self):
        raw = "".join(self.parts).replace("\xa0", " ")
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.splitlines()]
        out, blank = [], False
        for line in lines:
            if line:
                out.append(line)
                blank = False
            elif not blank:
                out.append("")
                blank = True
        return "\n".join(out).strip()


def _decode_header(value):
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return str(value)


def _decode_part(part):
    payload = part.get_payload(decode=True)
    if payload is None:
        return ""
    charset = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(charset, errors="replace")
    except (LookupError, UnicodeDecodeError):
        return payload.decode("utf-8", errors="replace")


def _html_to_text(html):
    parser = _HTMLTextExtractor()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        return re.sub(r"<[^>]+>", " ", html)
    return parser.text()


def parse_raw_email(raw_bytes):
    """Transforme un message RFC822 brut en dictionnaire exploitable par `ingest_email`."""
    msg = message_from_bytes(raw_bytes)
    from_name, from_email = parseaddr(_decode_header(msg.get("From", "")))
    _, reply_to = parseaddr(_decode_header(msg.get("Reply-To", "")))
    recipient = ""
    for header in ("Delivered-To", "X-Original-To", "To", "Cc"):
        value = msg.get(header)
        if value:
            recipient = _decode_header(value)
            break
    plain_parts, html_parts, attachments = [], [], []
    for part in msg.walk():
        if part.is_multipart():
            continue
        content_type = part.get_content_type()
        disposition = part.get_content_disposition() or ""
        filename = _decode_header(part.get_filename() or "").strip()
        if filename and (disposition == "attachment" or disposition != "inline"):
            payload = part.get_payload(decode=True) or b""
            attachments.append({
                "filename": os.path.basename(filename)[:200],
                "content_type": content_type,
                "content": payload,
            })
            continue
        if filename and disposition == "inline":
            continue
        if content_type == "text/plain":
            plain_parts.append(_decode_part(part))
        elif content_type == "text/html":
            html_parts.append(_decode_part(part))
    body = "\n".join(p for p in plain_parts if p.strip()).strip()
    if not body and html_parts:
        body = _html_to_text("\n".join(html_parts))
    return {
        "message_id": (msg.get("Message-ID") or msg.get("Message-Id") or "").strip(),
        "sender": from_email.strip().lower(),
        "sender_name": from_name.strip(),
        "reply_to": reply_to.strip().lower(),
        "recipient": recipient.strip(),
        "subject": _decode_header(msg.get("Subject", "")).strip(),
        "body": body,
        "attachments": attachments,
        "auto_submitted": (msg.get("Auto-Submitted") or "").strip().lower(),
        "precedence": (msg.get("Precedence") or "").strip().lower(),
        "auto_reply": (msg.get("X-Autoreply") or msg.get("X-Autorespond") or "").strip().lower(),
        "list_id": (msg.get("List-Id") or "").strip(),
    }


def payload_to_email_data(payload):
    """Convertit un payload JSON / formulaire (webhook) en dictionnaire type `parse_raw_email`."""
    name, email_addr = parseaddr(str(payload.get("from") or ""))
    sender = str(payload.get("from_email") or payload.get("sender") or "").strip().lower()
    if not sender:
        sender = email_addr.strip().lower()
        if not name:
            name = str(payload.get("from_name") or "").strip()
    attachments = []
    for att in payload.get("attachments") or []:
        if not isinstance(att, dict):
            continue
        raw_content = att.get("content") if att.get("content") is not None else att.get("content_base64")
        if isinstance(raw_content, str):
            try:
                content = base64.b64decode(raw_content)
            except Exception:
                continue
        elif isinstance(raw_content, (bytes, bytearray)):
            content = bytes(raw_content)
        else:
            continue
        attachments.append({
            "filename": os.path.basename(str(att.get("filename") or "").strip())[:200],
            "content_type": str(att.get("content_type") or ""),
            "content": content,
        })
    return {
        "message_id": str(payload.get("message_id") or "").strip(),
        "sender": sender,
        "sender_name": str(payload.get("from_name") or name or "").strip(),
        "reply_to": str(payload.get("reply_to") or "").strip().lower(),
        "recipient": str(payload.get("to") or payload.get("recipient") or "").strip(),
        "subject": str(payload.get("subject") or "").strip(),
        "body": str(payload.get("body") or payload.get("text") or payload.get("plain") or "").strip(),
        "attachments": attachments,
        "auto_submitted": str(payload.get("auto_submitted") or "").strip().lower(),
        "precedence": str(payload.get("precedence") or "").strip().lower(),
        "auto_reply": str(payload.get("auto_reply") or "").strip().lower(),
        "list_id": str(payload.get("list_id") or "").strip(),
    }


def _split_name(name, email_addr):
    name = re.sub(r"\s+", " ", (name or "").strip().strip('"'))
    if not name:
        local = email_addr.split("@", 1)[0]
        name = local.replace(".", " ").replace("_", " ").title()
    parts = name.split(" ", 1)
    return parts[0][:80], (parts[1] if len(parts) > 1 else "")[:80]


def _clean_reply_body(text):
    lines = []
    for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.lstrip().startswith(">"):
            continue
        lines.append(line.rstrip())
    return "\n".join(lines).strip()[:50000]


def _clean_subject(subject):
    cleaned = re.sub(r"^(?:(?:re|fw|fwd|tr|rép|rv|aw)\s*:\s*)+", "", subject or "", flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _allowed_domains(config):
    return {d.strip().lower() for d in (config.allowed_domains or "").split(",") if d.strip()}


def _find_ticket(subject, body):
    for candidate in (subject or "", (body or "")[:5000]):
        match = TICKET_REF_RE.search(candidate)
        if match:
            ticket = Ticket.objects.select_related("requester", "assignee").filter(number__iexact=match.group(1)).first()
            if ticket:
                if ticket.merged_into_id:
                    ticket = ticket.merged_into
                return ticket
    return None


def _store_attachment(ticket, comment, user, att):
    filename = os.path.basename(str(att.get("filename") or "").strip())[:200]
    content = att.get("content") or b""
    if not filename or not content:
        return None
    ext = os.path.splitext(filename)[1].lower().lstrip(".")
    if not ext or ext not in settings.ATTACHMENT_ALLOWED_EXTENSIONS:
        return None
    if len(content) > settings.ATTACHMENT_MAX_BYTES:
        return None
    try:
        stored_name = f"{uuid.uuid4().hex}.{ext}"
        attachment = TicketAttachment.objects.create(
            ticket=ticket,
            comment=comment,
            uploaded_by=user,
            file=ContentFile(content, name=stored_name),
            filename=filename,
            content_type=str(att.get("content_type") or "")[:100],
            size=len(content),
        )
        services.add_history(ticket, user, "attachment_added", "attachment", "", filename)
        return attachment
    except Exception as exc:
        logger.warning("Pièce jointe email ignorée (%s) : %s", filename, exc)
        return None


def _save_attachments(ticket, comment, user, attachments):
    return [a for a in (_store_attachment(ticket, comment, user, att) for att in (attachments or [])) if a]


def _finish(record, action, detail="", ticket=None):
    record.action = action
    record.detail = (detail or "")[:4000]
    if ticket is not None:
        record.ticket = ticket
    record.save(update_fields=["action", "detail", "ticket"])
    return record


@transaction.atomic
def ingest_email(data, raw=None):
    """Traite un email entrant.

    Retourne `(record, duplicate)`. Un message déjà vu (même Message-ID) n'est jamais retraité.
    """
    config = InboundEmailConfig.load()
    sender = str(data.get("sender") or "").strip().lower()
    subject = str(data.get("subject") or "").strip()[:500]
    message_id = str(data.get("message_id") or "").strip()[:255]
    if not message_id:
        if raw:
            message_id = f"<{hashlib.sha1(raw).hexdigest()}@inbound.local>"
        else:
            message_id = f"<{uuid.uuid4().hex}@inbound.local>"
    defaults = {
        "sender": sender[:255],
        "sender_name": str(data.get("sender_name") or "").strip()[:255],
        "recipient": str(data.get("recipient") or "").strip()[:255],
        "subject": subject,
        "action": "ignored",
    }
    try:
        with transaction.atomic():
            record = InboundEmail.objects.create(message_id=message_id, **defaults)
    except Exception:
        existing = InboundEmail.objects.filter(message_id=message_id).first()
        if existing:
            return existing, True
        raise

    try:
        if "@" not in sender or sender.endswith("@"):
            _finish(record, "ignored", "Expéditeur absent ou adresse invalide.")
            return record, False

        ignored_addresses = {config.address.strip().lower(), settings.DEFAULT_FROM_EMAIL.strip().lower()}
        if sender in ignored_addresses:
            _finish(record, "ignored", "Message émis par l'adresse du helpdesk (anti-boucle).")
            return record, False

        if (data.get("auto_submitted") not in ("", "no")) or data.get("precedence") in ("bulk", "junk", "list"):
            _finish(record, "ignored", "Message automatique ou de liste de diffusion.")
            return record, False
        if str(data.get("auto_reply") or "").lower() in ("yes", "true", "1"):
            _finish(record, "ignored", "Réponse automatique (absence du bureau).")
            return record, False
        if data.get("list_id") or AUTO_REPLY_SUBJECT_RE.match(subject or ""):
            _finish(record, "ignored", "Message automatique ou de liste de diffusion.")
            return record, False

        body = _clean_reply_body(str(data.get("body") or ""))
        if len(body) < 2 and not data.get("attachments"):
            _finish(record, "ignored", "Message vide.")
            return record, False

        sender_name = str(data.get("sender_name") or "").strip()
        ticket = _find_ticket(subject, body)
        existing_user = User.objects.filter(email__iexact=sender).first()

        if ticket is not None:
            if not existing_user or not existing_user.is_active:
                _finish(record, "ignored", "Expéditeur inconnu ou désactivé pour ce ticket.")
                return record, False
            if existing_user != ticket.requester and not user_has_perm(existing_user, "ticket.view_all"):
                _finish(record, "ignored", "Expéditeur non autorisé à commenter ce ticket.")
                return record, False
            if not user_has_perm(existing_user, "ticket.comment"):
                _finish(record, "ignored", "Expéditeur non autorisé à commenter un ticket.")
                return record, False

            author = existing_user
            if author == ticket.requester and ticket.status in ("resolved", "closed") and ticket.approval_status != "pending":
                services.transition(ticket, "open", author, note="", ip=None)
                ticket.refresh_from_db()
            comment_body = body or "(message sans contenu)"
            comment = services.add_comment(ticket, author, comment_body, is_internal=False)
            attachments = _save_attachments(ticket, comment, author, data.get("attachments"))
            audit.log(author, "ticket.email_comment", "ticket", ticket.number, {"sender": sender}, None)
            detail = f"{ticket.number}" + (f" · {len(attachments)} pièce(s) jointe(s)" if attachments else "")
            _finish(record, "comment_added", detail, ticket)
            return record, False

        # Nouveau ticket
        domains = _allowed_domains(config)
        domain = sender.rsplit("@", 1)[-1]
        if domains and domain not in domains:
            _finish(record, "ignored", f"Domaine expéditeur non autorisé ({domain}).")
            return record, False

        if existing_user:
            if not existing_user.is_active:
                _finish(record, "ignored", "Compte expéditeur désactivé.")
                return record, False
            requester = existing_user
        else:
            first, last = _split_name(sender_name, sender)
            requester = User.objects.create_user(
                email=sender, password=None, first_name=first, last_name=last, role="requester",
            )
            audit.log(None, "user.created_from_email", "user", requester.email, {"sender": sender}, None)

        clean_subject = _clean_subject(subject)
        if len(clean_subject) < 3:
            first_line = next((line.strip() for line in body.splitlines() if line.strip()), "")
            clean_subject = first_line[:120] or "Demande reçue par email"
        title = clean_subject[:240]
        description = body.strip()[:50000]
        if len(description) < 5:
            description = f"{description or '(message vide)'} — email envoyé par {sender}"
        ticket_type = "request" if re.match(r"^(demande|request)\b", clean_subject, re.IGNORECASE) else "incident"
        ticket = services.create_ticket(
            requester=requester,
            title=title,
            description=description,
            type=ticket_type,
            priority="normal",
            urgency="normal",
            impact="normal",
            source="email",
            actor=requester,
        )
        services.add_history(ticket, requester, "email_received", "source", "", f"{sender} · {message_id[:120]}")
        attachments = _save_attachments(ticket, None, requester, data.get("attachments"))
        audit.log(requester, "ticket.created_from_email", "ticket", ticket.number, {"sender": sender, "subject": subject[:240]}, None)

        link = f"{settings.FRONTEND_URL.rstrip('/')}/tickets/{ticket.id}"
        confirmation = (
            f"Bonjour,\n\nVotre demande a bien été enregistrée sous le numéro {ticket.number} : « {ticket.title} ».\n"
            f"Suivi : {link}\n\n"
            f"Pour ajouter une réponse, répondez à cet email en conservant [{ticket.number}] dans l'objet.\n"
        )
        try:
            send_email_task.delay(f"[{ticket.number}] Votre demande a bien été enregistrée", confirmation, [sender])
        except Exception as exc:
            logger.warning("Confirmation email non mise en file pour %s : %s", sender, exc)

        detail = ticket.number + (f" · {len(attachments)} pièce(s) jointe(s)" if attachments else "")
        _finish(record, "ticket_created", detail, ticket)
        return record, False
    except Exception as exc:
        logger.exception("Échec du traitement de l'email entrant %s", message_id)
        record.action = "failed"
        record.detail = str(exc)[:4000]
        record.save(update_fields=["action", "detail"])
        return record, False
