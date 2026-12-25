from django.conf import settings
from django.db import models, transaction

from apps.core.utils import next_number


class Problem(models.Model):
    STATUS_CHOICES = [
        ("identified", "Identifié"),
        ("investigating", "En analyse"),
        ("known_error", "Erreur connue"),
        ("workaround", "Solution temporaire en place"),
        ("resolved", "Résolu"),
        ("closed", "Fermé"),
    ]
    PRIORITY_CHOICES = [("low", "Basse"), ("normal", "Normale"), ("high", "Haute"), ("critical", "Critique")]

    number = models.CharField(max_length=20, unique=True, editable=False)
    title = models.CharField(max_length=240)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="identified", db_index=True)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="normal")
    category = models.ForeignKey("tickets.Category", on_delete=models.SET_NULL, null=True, blank=True, related_name="problems")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="owned_problems")
    root_cause = models.TextField(blank=True)
    workaround = models.TextField(blank=True)
    permanent_fix = models.TextField(blank=True)
    is_published = models.BooleanField(default=False, help_text="Erreur connue publiée dans la base de connaissances.")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="created_problems")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.number} — {self.title}"

    def save(self, *args, **kwargs):
        if not self.number:
            with transaction.atomic():
                self.number = next_number(Problem, "number", "PB", width=4)
                super().save(*args, **kwargs)
            return
        super().save(*args, **kwargs)
