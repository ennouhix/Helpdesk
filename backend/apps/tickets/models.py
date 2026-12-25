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
        ("open", "Ouvert"),
        ("in_progress", "En cours"),
        ("pending", "En attente"),
        ("resolved", "Résolu"),
        ("closed", "Fermé"),
    ]
    SOURCE_CHOICES = [("portal", "Portail"), ("agent", "Agent"), ("ai", "Assistant IA"), ("email", "Email")]

    number = models.CharField(max_length=20, unique=True, editable=False)
    title = models.CharField(max_length=240)
    description = models.TextField()
    type = models.CharField(max_length=12, choices=TYPE_CHOICES, default="incident", db_index=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
    subcategory = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="subcategory_tickets")
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="normal", db_index=True)
    urgency = models.CharField(max_length=10, choices=LEVEL_CHOICES, default="normal")
    impact = models.CharField(max_length=10, choices=LEVEL_CHOICES, default="normal")
    status = models.CharField(max_length=14, choices=STATUS_CHOICES, default="new", db_index=True)

    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_tickets")
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_tickets")
    team = models.ForeignKey("accounts.Team", on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
    problem = models.ForeignKey("problems.Problem", on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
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
