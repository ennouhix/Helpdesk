from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("notifications", "0003_alter_notification_kind"),
    ]

    operations = [
        migrations.AlterField(
            model_name="notification",
            name="kind",
            field=models.CharField(
                choices=[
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
                ],
                default="info",
                max_length=20,
            ),
        ),
    ]
