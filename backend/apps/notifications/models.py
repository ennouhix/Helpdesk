from django.conf import settings
from django.db import models


class Notification(models.Model):
    KIND_CHOICES = [
        ("info", "Info"),
        ("ticket", "Ticket"),
        ("assignment", "Affectation"),
        ("status", "Statut"),
        ("comment", "Commentaire"),
        ("sla", "SLA"),
        ("resolution", "Résolution"),
        ("change", "Changement"),
        ("problem", "Problème"),
        ("approval", "Approbation"),
        ("asset", "Parc informatique"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=180)
    message = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="info")
    link = models.CharField(max_length=200, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read"])]

    def __str__(self):
        return f"{self.user.email}: {self.title}"


class NotificationPreference(models.Model):
    """Préférences de notification par utilisateur (in-app / email / types masqués)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preferences"
    )
    email_enabled = models.BooleanField(default=True)
    in_app_enabled = models.BooleanField(default=True)
    muted_kinds = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Préférences notifications {self.user.email}"
