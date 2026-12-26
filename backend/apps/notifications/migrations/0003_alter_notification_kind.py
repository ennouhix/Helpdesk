from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("notifications", "0002_notificationpreference"),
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
                ],
                default="info",
                max_length=20,
            ),
        ),
    ]
