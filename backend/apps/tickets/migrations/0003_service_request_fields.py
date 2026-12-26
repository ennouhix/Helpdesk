import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0001_initial"),
        ("tickets", "0002_workflow_qualification_assigned_criticality"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="ticket",
            name="service",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name="tickets", to="catalog.service",
            ),
        ),
        migrations.AddField(
            model_name="ticket",
            name="service_data",
            field=models.JSONField(blank=True, default=dict, help_text="Réponses au formulaire dynamique du service."),
        ),
        migrations.AddField(
            model_name="ticket",
            name="approval_status",
            field=models.CharField(
                choices=[
                    ("none", "Non requise"),
                    ("pending", "En attente d'approbation"),
                    ("approved", "Approuvée"),
                    ("rejected", "Refusée"),
                ],
                db_index=True, default="none", max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="ticket",
            name="approval_note",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="ticket",
            name="approved_by",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name="approved_service_requests", to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="ticket",
            name="approved_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
