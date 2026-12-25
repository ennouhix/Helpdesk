from django.conf import settings
from django.db import models, transaction

from apps.core.utils import next_number


class ChangeRequest(models.Model):
    TYPE_CHOICES = [("standard", "Standard"), ("normal", "Normal"), ("urgent", "Urgent")]
    STATUS_CHOICES = [
        ("draft", "Brouillon"),
        ("assessment", "Analyse"),
        ("pending_approval", "En attente d'approbation"),
        ("approved", "Approuvé"),
        ("rejected", "Rejeté"),
        ("scheduled", "Planifié"),
        ("in_progress", "En cours d'exécution"),
        ("completed", "Terminé"),
        ("failed", "Échoué"),
        ("cancelled", "Annulé"),
    ]
    RISK_CHOICES = [("low", "Faible"), ("medium", "Moyen"), ("high", "Élevé"), ("critical", "Critique")]

    number = models.CharField(max_length=20, unique=True, editable=False)
    title = models.CharField(max_length=240)
    description = models.TextField()
    change_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default="normal")
    status = models.CharField(max_length=18, choices=STATUS_CHOICES, default="draft", db_index=True)
    risk_level = models.CharField(max_length=10, choices=RISK_CHOICES, default="low")
    risk_analysis = models.TextField(blank=True)
    impact_description = models.TextField(blank=True)
    implementation_plan = models.TextField(blank=True)
    rollback_plan = models.TextField(blank=True)
    planned_start = models.DateTimeField(null=True, blank=True)
    planned_end = models.DateTimeField(null=True, blank=True)
    actual_start = models.DateTimeField(null=True, blank=True)
    actual_end = models.DateTimeField(null=True, blank=True)
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="change_requests")
    implementer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="implemented_changes")
    category = models.ForeignKey("tickets.Category", on_delete=models.SET_NULL, null=True, blank=True, related_name="changes")
    cab_meeting = models.ForeignKey("CABMeeting", on_delete=models.SET_NULL, null=True, blank=True, related_name="changes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.number} — {self.title}"

    def save(self, *args, **kwargs):
        if not self.number:
            with transaction.atomic():
                self.number = next_number(ChangeRequest, "number", "CH", width=4)
                super().save(*args, **kwargs)
            return
        super().save(*args, **kwargs)


class ChangeApproval(models.Model):
    DECISION_CHOICES = [("pending", "En attente"), ("approved", "Approuvé"), ("rejected", "Rejeté")]
    change = models.ForeignKey(ChangeRequest, on_delete=models.CASCADE, related_name="approvals")
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="change_approvals")
    decision = models.CharField(max_length=10, choices=DECISION_CHOICES, default="pending")
    comment = models.TextField(blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("change", "approver")
        ordering = ["requested_at"]


class CABMeeting(models.Model):
    title = models.CharField(max_length=200)
    date = models.DateTimeField()
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.title} ({self.date:%d/%m/%Y})"
