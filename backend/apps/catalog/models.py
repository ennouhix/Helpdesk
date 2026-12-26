from django.db import models
from django.utils.text import slugify


class ServiceCategory(models.Model):
    """Catégorie du catalogue de services (ex. : Accès & comptes, Poste de travail)."""

    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=40, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "catégorie de service"
        verbose_name_plural = "catégories de services"

    def __str__(self):
        return self.name


class Service(models.Model):
    """Service proposé au catalogue (demandes de service type `request`)."""

    PRIORITY_CHOICES = [("low", "Basse"), ("normal", "Normale"), ("high", "Haute"), ("critical", "Critique")]

    name = models.CharField(max_length=160, unique=True)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    category = models.ForeignKey(
        ServiceCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="services"
    )
    description = models.TextField(blank=True)
    instructions = models.TextField(blank=True, help_text="Informations affichées au demandeur avant de formuler la demande.")
    icon = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_public = models.BooleanField(default=True, help_text="Visible depuis le portail demandeur.")
    requires_approval = models.BooleanField(default=False)
    default_team = models.ForeignKey(
        "accounts.Team", on_delete=models.SET_NULL, null=True, blank=True, related_name="services"
    )
    default_category = models.ForeignKey(
        "tickets.Category", on_delete=models.SET_NULL, null=True, blank=True, related_name="services"
    )
    default_priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="normal")
    estimated_delivery_days = models.PositiveSmallIntegerField(null=True, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:160] or "service"
            slug = base
            i = 2
            while Service.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                suffix = f"-{i}"
                slug = f"{base[: 180 - len(suffix)]}{suffix}"
                i += 1
            self.slug = slug
        super().save(*args, **kwargs)


class ServiceField(models.Model):
    """Champ dynamique du formulaire d'une demande de service."""

    FIELD_TYPES = [
        ("text", "Texte court"),
        ("textarea", "Texte long"),
        ("select", "Liste déroulante"),
        ("number", "Nombre"),
        ("date", "Date"),
        ("checkbox", "Case à cocher"),
        ("email", "Email"),
    ]

    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="fields")
    key = models.SlugField(max_length=60)
    label = models.CharField(max_length=160)
    field_type = models.CharField(max_length=16, choices=FIELD_TYPES, default="text")
    required = models.BooleanField(default=False)
    options = models.JSONField(default=list, blank=True)
    placeholder = models.CharField(max_length=200, blank=True)
    help_text = models.CharField(max_length=240, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
        unique_together = ("service", "key")

    def __str__(self):
        return f"{self.service.name} · {self.label}"
