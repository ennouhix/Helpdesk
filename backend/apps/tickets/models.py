from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from apps.core.utils import next_number


class Category(models.Model):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="children")
    default_team = models.ForeignKey(
        "accounts.Team", on_delete=models.SET_NULL, null=True, blank=True, related_name="categories"
    )

    class Meta:
        ordering = ["name"]
        unique_together = ("name", "parent")

    def __str__(self):
        return self.name

    @property
    def full_name(self):
        return f"{self.parent.name} / {self.name}" if self.parent else self.name


class Ticket(models.Model):
    TYPE_CHOICES = [
        ("incident", "Incident"),
        ("request", "Demande"),
        ("problem", "Problème"),
        ("change", "Changement"),
    ]
    PRIORITY_CHOICES = [("low", "Basse"), ("normal", "Normale"), ("high", "Haute"), ("critical", "Critique")]
    LEVEL_CHOICES = [("low", "Bas"), ("normal", "Normal"), ("high", "Élevé")]
    STATUS_CHOICES = [
        ("new", "Nouveau"),
        ("qualification", "Qualification"),
        ("open", "Ouvert"),
        ("assigned", "Assigné"),
        ("in_progress", "En cours"),
        ("pending", "En attente"),
        ("resolved", "Résolu"),
        ("closed", "Fermé"),
    ]
    CRITICALITY_CHOICES = [("low", "Faible"), ("normal", "Modérée"), ("high", "Élevée"), ("critical", "Critique")]
    SOURCE_CHOICES = [("portal", "Portail"), ("agent", "Agent"), ("ai", "Assistant IA"), ("email", "Email")]
    APPROVAL_STATUS_CHOICES = [
        ("none", "Non requise"),
        ("pending", "En attente d'approbation"),
        ("approved", "Approuvée"),
        ("rejected", "Refusée"),
    ]

    number = models.CharField(max_length=20, unique=True, editable=False)
    title = models.CharField(max_length=240)
    description = models.TextField()
    type = models.CharField(max_length=12, choices=TYPE_CHOICES, default="incident", db_index=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
    subcategory = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="subcategory_tickets")
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="normal", db_index=True)
    urgency = models.CharField(max_length=10, choices=LEVEL_CHOICES, default="normal")
    impact = models.CharField(max_length=10, choices=LEVEL_CHOICES, default="normal")
    criticality = models.CharField(max_length=10, choices=CRITICALITY_CHOICES, default="normal")
    is_major = models.BooleanField(default=False, db_index=True, help_text="Incident majeur (escalade automatique).")
    status = models.CharField(max_length=14, choices=STATUS_CHOICES, default="new", db_index=True)

    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_tickets")
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_tickets")
    team = models.ForeignKey("accounts.Team", on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
    problem = models.ForeignKey("problems.Problem", on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
    service = models.ForeignKey("catalog.Service", on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
    service_data = models.JSONField(default=dict, blank=True, help_text="Réponses au formulaire dynamique du service.")
    approval_status = models.CharField(max_length=10, choices=APPROVAL_STATUS_CHOICES, default="none", db_index=True)
    approval_note = models.TextField(blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_service_requests")
    approved_at = models.DateTimeField(null=True, blank=True)
    change = models.ForeignKey("changes.ChangeRequest", on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
    assets = models.ManyToManyField("assets.Asset", blank=True, related_name="tickets")

    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="portal")
    tags = models.JSONField(default=list, blank=True)
    merged_into = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="merged_tickets")

    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    first_response_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    # SLA
    sla_policy = models.ForeignKey("sla.SLAPolicy", on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
    response_due_at = models.DateTimeField(null=True, blank=True)
    resolution_due_at = models.DateTimeField(null=True, blank=True, db_index=True)
    sla_paused_at = models.DateTimeField(null=True, blank=True)
    sla_paused_seconds = models.PositiveIntegerField(default=0)
    sla_paused_response_remaining = models.PositiveIntegerField(default=0)
    sla_paused_resolution_remaining = models.PositiveIntegerField(default=0)
    response_breached = models.BooleanField(default=False)
    resolution_breached = models.BooleanField(default=False)
    sla_alerted = models.BooleanField(default=False)

    reopened_count = models.PositiveIntegerField(default=0)
    satisfaction_score = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "priority"]),
            models.Index(fields=["assignee", "status"]),
            models.Index(fields=["team", "status"]),
        ]

    def __str__(self):
        return f"{self.number} — {self.title}"

    def save(self, *args, **kwargs):
        if not self.number:
            with transaction.atomic():
                self.number = next_number(Ticket, "number", "TK")
                super().save(*args, **kwargs)
            return
        super().save(*args, **kwargs)

    @property
    def is_open(self):
        return self.status not in ("resolved", "closed")


class TicketComment(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ticket_comments")
    body = models.TextField()
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Commentaire {self.pk} sur {self.ticket.number}"


class TicketAttachment(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="attachments")
    comment = models.ForeignKey(TicketComment, on_delete=models.SET_NULL, null=True, blank=True, related_name="attachments")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="uploads")
    file = models.FileField(upload_to="attachments/%Y/%m/")
    filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class TicketHistory(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="history")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="ticket_history")
    action = models.CharField(max_length=60)
    field = models.CharField(max_length=60, blank=True)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class TicketRelation(models.Model):
    RELATION_CHOICES = [
        ("duplicate", "Doublon"),
        ("related", "Lié"),
        ("blocks", "Bloque"),
        ("blocked_by", "Bloqué par"),
    ]
    from_ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="outgoing_relations")
    to_ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="incoming_relations")
    relation_type = models.CharField(max_length=16, choices=RELATION_CHOICES, default="related")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("from_ticket", "to_ticket", "relation_type")
        ordering = ["-created_at"]


class CSAT(models.Model):
    ticket = models.OneToOneField(Ticket, on_delete=models.CASCADE, related_name="csat")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="csat_entries")
    score = models.PositiveSmallIntegerField()
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class InboundEmailConfig(models.Model):
    """Configuration (singleton pk=1) de la boîte email entrante : création de tickets par email."""
    address = models.EmailField(default="support@helpdesk.local", help_text="Adresse de réception (ex. support@helpdesk.com).")
    imap_host = models.CharField(max_length=255, blank=True)
    imap_port = models.PositiveIntegerField(default=993)
    imap_user = models.CharField(max_length=255, blank=True)
    imap_password = models.CharField(max_length=255, blank=True)
    imap_ssl = models.BooleanField(default=True)
    imap_folder = models.CharField(max_length=120, default="INBOX")
    polling_enabled = models.BooleanField(default=True)
    allowed_domains = models.CharField(max_length=500, blank=True, help_text="Domaines autorisés séparés par des virgules (vide = tous).")
    webhook_token = models.CharField(max_length=64, blank=True)
    last_polled_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Configuration email entrant"
        verbose_name_plural = "Configuration email entrant"

    @classmethod
    def load(cls):
        """Retourne la configuration unique, initialisée depuis l'environnement au premier accès."""
        import secrets

        from django.conf import settings

        obj = cls.objects.filter(pk=1).first()
        if obj is None:
            domains = getattr(settings, "INBOUND_EMAIL_ALLOWED_DOMAINS", []) or []
            if isinstance(domains, str):
                domains = [d.strip() for d in domains.split(",") if d.strip()]
            obj = cls.objects.create(
                pk=1,
                address=getattr(settings, "INBOUND_EMAIL_ADDRESS", "support@helpdesk.local"),
                imap_host=getattr(settings, "INBOUND_EMAIL_IMAP_HOST", ""),
                imap_port=int(getattr(settings, "INBOUND_EMAIL_IMAP_PORT", 993) or 993),
                imap_user=getattr(settings, "INBOUND_EMAIL_IMAP_USER", ""),
                imap_password=getattr(settings, "INBOUND_EMAIL_IMAP_PASSWORD", ""),
                imap_ssl=bool(getattr(settings, "INBOUND_EMAIL_IMAP_SSL", True)),
                imap_folder=getattr(settings, "INBOUND_EMAIL_IMAP_FOLDER", "INBOX") or "INBOX",
                polling_enabled=bool(getattr(settings, "INBOUND_EMAIL_POLLING_ENABLED", True)),
                allowed_domains=",".join(domains),
                webhook_token=getattr(settings, "INBOUND_EMAIL_TOKEN", "") or secrets.token_urlsafe(32),
            )
        elif not obj.webhook_token:
            obj.webhook_token = getattr(settings, "INBOUND_EMAIL_TOKEN", "") or secrets.token_urlsafe(32)
            obj.save(update_fields=["webhook_token"])
        return obj

    def __str__(self):
        return f"Email entrant <{self.address}>"


class InboundEmail(models.Model):
    """Journal des emails entrants traités (déduplication par Message-ID et traçabilité)."""
    ACTION_CHOICES = [
        ("ticket_created", "Ticket créé"),
        ("comment_added", "Commentaire ajouté"),
        ("ignored", "Ignoré"),
        ("failed", "Échec"),
    ]
    message_id = models.CharField(max_length=255, unique=True)
    sender = models.CharField(max_length=255)
    sender_name = models.CharField(max_length=255, blank=True)
    recipient = models.CharField(max_length=255, blank=True)
    subject = models.CharField(max_length=500, blank=True)
    ticket = models.ForeignKey(Ticket, on_delete=models.SET_NULL, null=True, blank=True, related_name="inbound_emails")
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, default="ignored")
    detail = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.sender} — {self.subject[:60]} ({self.get_action_display()})"
