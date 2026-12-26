from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("tickets", "0003_service_request_fields"),
    ]

    operations = [
        migrations.CreateModel(
            name="InboundEmailConfig",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("address", models.EmailField(default="support@helpdesk.local", help_text="Adresse de réception (ex. support@helpdesk.com).", max_length=254)),
                ("imap_host", models.CharField(blank=True, max_length=255)),
                ("imap_port", models.PositiveIntegerField(default=993)),
                ("imap_user", models.CharField(blank=True, max_length=255)),
                ("imap_password", models.CharField(blank=True, max_length=255)),
                ("imap_ssl", models.BooleanField(default=True)),
                ("imap_folder", models.CharField(default="INBOX", max_length=120)),
                ("polling_enabled", models.BooleanField(default=True)),
                ("allowed_domains", models.CharField(blank=True, help_text="Domaines autorisés séparés par des virgules (vide = tous).", max_length=500)),
                ("webhook_token", models.CharField(blank=True, max_length=64)),
                ("last_polled_at", models.DateTimeField(blank=True, null=True)),
                ("last_error", models.TextField(blank=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Configuration email entrant",
                "verbose_name_plural": "Configuration email entrant",
            },
        ),
        migrations.CreateModel(
            name="InboundEmail",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("message_id", models.CharField(max_length=255, unique=True)),
                ("sender", models.CharField(max_length=255)),
                ("sender_name", models.CharField(blank=True, max_length=255)),
                ("recipient", models.CharField(blank=True, max_length=255)),
                ("subject", models.CharField(blank=True, max_length=500)),
                ("action", models.CharField(choices=[("ticket_created", "Ticket créé"), ("comment_added", "Commentaire ajouté"), ("ignored", "Ignoré"), ("failed", "Échec")], default="ignored", max_length=20)),
                ("detail", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("ticket", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="inbound_emails", to="tickets.ticket")),
            ],
            options={
                "ordering": ["-created_at"],
            },
        ),
    ]
