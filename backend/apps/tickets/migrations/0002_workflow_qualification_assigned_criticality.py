from django.db import migrations, models


def migrate_open_statuses(apps, schema_editor):
    """Mapping compatible : `open` existant reste `open` (aucune perte de données)."""
    Ticket = apps.get_model("tickets", "Ticket")
    # Les tickets déjà affectés à un agent passent en `assigned`, les autres restent `open`.
    Ticket.objects.filter(status="open", assignee__isnull=False).update(status="assigned")


class Migration(migrations.Migration):

    dependencies = [
        ("tickets", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="ticket",
            name="status",
            field=models.CharField(
                choices=[
                    ("new", "Nouveau"),
                    ("qualification", "Qualification"),
                    ("open", "Ouvert"),
                    ("assigned", "Assigné"),
                    ("in_progress", "En cours"),
                    ("pending", "En attente"),
                    ("resolved", "Résolu"),
                    ("closed", "Fermé"),
                ],
                db_index=True,
                default="new",
                max_length=14,
            ),
        ),
        migrations.AddField(
            model_name="ticket",
            name="criticality",
            field=models.CharField(
                choices=[
                    ("low", "Faible"),
                    ("normal", "Modérée"),
                    ("high", "Élevée"),
                    ("critical", "Critique"),
                ],
                default="normal",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="ticket",
            name="is_major",
            field=models.BooleanField(
                db_index=True,
                default=False,
                help_text="Incident majeur (escalade automatique).",
            ),
        ),
        migrations.RunPython(migrate_open_statuses, migrations.RunPython.noop),
    ]
