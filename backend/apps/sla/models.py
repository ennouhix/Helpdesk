from django.db import models

from apps.tickets.models import Category


class Calendar(models.Model):
    name = models.CharField(max_length=120, unique=True)
    timezone = models.CharField(max_length=64, default="Europe/Paris")
    # jours ouvrés : 0=lundi ... 6=dimanche
    working_days = models.JSONField(default=list)  # ex. [0,1,2,3,4]
    start_time = models.TimeField(default="09:00")
    end_time = models.TimeField(default="18:00")
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Holiday(models.Model):
    calendar = models.ForeignKey(Calendar, on_delete=models.CASCADE, related_name="holidays")
    date = models.DateField()
    name = models.CharField(max_length=120, blank=True)

    class Meta:
        unique_together = ("calendar", "date")
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} {self.name}"


class SLAPolicy(models.Model):
    PRIORITY_CHOICES = [("low", "Basse"), ("normal", "Normale"), ("high", "Haute"), ("critical", "Critique")]
    name = models.CharField(max_length=140)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, blank=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="sla_policies")
    response_minutes = models.PositiveIntegerField(help_text="Délai de prise en charge en minutes ouvrées.")
    resolution_minutes = models.PositiveIntegerField(help_text="Délai de résolution en minutes ouvrées.")
    pause_statuses = models.JSONField(default=list, blank=True)
    warn_percent = models.PositiveSmallIntegerField(default=80)
    calendar = models.ForeignKey(Calendar, on_delete=models.PROTECT, related_name="policies", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-category_id", "-priority", "name"]

    def __str__(self):
        return self.name
