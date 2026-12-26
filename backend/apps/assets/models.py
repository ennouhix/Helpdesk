from django.conf import settings
from django.db import models, transaction

from apps.core.utils import next_number


class Asset(models.Model):
    TYPE_CHOICES = [
        ("computer", "Ordinateur"),
        ("printer", "Imprimante"),
        ("server", "Serveur"),
        ("network", "Équipement réseau"),
        ("software", "Logiciel / Licence"),
        ("other", "Autre"),
    ]
    STATUS_CHOICES = [
        ("in_use", "En service"),
        ("in_stock", "En stock"),
        ("maintenance", "En maintenance"),
        ("retired", "Retiré"),
        ("lost", "Perdu"),
    ]
    CRITICALITY_CHOICES = [
        ("low", "Faible"),
        ("normal", "Normale"),
        ("high", "Haute"),
        ("critical", "Critique"),
    ]
    asset_tag = models.CharField(max_length=30, unique=True, blank=True)
    name = models.CharField(max_length=160)
    asset_type = models.CharField(max_length=12, choices=TYPE_CHOICES, default="computer", db_index=True)
    manufacturer = models.CharField(max_length=100, blank=True)
    model = models.CharField(max_length=120, blank=True)
    serial_number = models.CharField(max_length=120, unique=True, null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="in_stock", db_index=True)
    criticality = models.CharField(max_length=10, choices=CRITICALITY_CHOICES, default="normal", db_index=True)
    vendor = models.CharField(max_length=120, blank=True)
    location = models.CharField(max_length=160, blank=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="assets")
    department = models.ForeignKey("accounts.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="assets")
    purchase_date = models.DateField(null=True, blank=True)
    warranty_end = models.DateField(null=True, blank=True)
    license_key = models.CharField(max_length=200, blank=True)
    license_seats = models.PositiveIntegerField(null=True, blank=True)
    license_expires = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    retired_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.asset_tag} — {self.name}"

    def save(self, *args, **kwargs):
        if not self.asset_tag:
            with transaction.atomic():
                self.asset_tag = next_number(Asset, "asset_tag", "AST", width=4)
                super().save(*args, **kwargs)
            return
        super().save(*args, **kwargs)


class AssetAssignment(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="assignments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="asset_assignments")
    assigned_at = models.DateTimeField(auto_now_add=True)
    unassigned_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=240, blank=True)


class AssetHistory(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="history")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=60)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class AssetRelation(models.Model):
    """Relation CMDB orientée : `asset` dépend / s'exécute sur / est hébergé sur `related_asset`…"""

    RELATION_TYPE_CHOICES = [
        ("depends_on", "Dépend de"),
        ("runs_on", "S'exécute sur"),
        ("hosted_on", "Hébergé sur"),
        ("connects_to", "Connecté à"),
        ("backed_up_by", "Sauvegardé par"),
    ]

    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="outgoing_relations")
    related_asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="incoming_relations")
    relation_type = models.CharField(max_length=16, choices=RELATION_TYPE_CHOICES, default="depends_on")
    note = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="asset_relations_created")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["asset", "related_asset", "relation_type"], name="uniq_asset_relation"),
            models.CheckConstraint(check=~models.Q(asset=models.F("related_asset")), name="asset_relation_no_self"),
        ]
        indexes = [
            models.Index(fields=["asset", "relation_type"]),
            models.Index(fields=["related_asset", "relation_type"]),
        ]

    def __str__(self):
        return f"{self.asset.asset_tag} {self.get_relation_type_display()} {self.related_asset.asset_tag}"
