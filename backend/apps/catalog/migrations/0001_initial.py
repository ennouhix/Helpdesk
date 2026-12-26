import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("accounts", "0001_initial"),
        ("tickets", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="ServiceCategory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120, unique=True)),
                ("description", models.TextField(blank=True)),
                ("icon", models.CharField(blank=True, max_length=40)),
                ("order", models.PositiveSmallIntegerField(default=0)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "catégorie de service",
                "verbose_name_plural": "catégories de services",
                "ordering": ["order", "name"],
            },
        ),
        migrations.CreateModel(
            name="Service",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=160, unique=True)),
                ("slug", models.SlugField(blank=True, max_length=180, unique=True)),
                ("description", models.TextField(blank=True)),
                ("instructions", models.TextField(blank=True, help_text="Informations affichées au demandeur avant de formuler la demande.")),
                ("icon", models.CharField(blank=True, max_length=40)),
                ("is_active", models.BooleanField(db_index=True, default=True)),
                ("is_public", models.BooleanField(default=True, help_text="Visible depuis le portail demandeur.")),
                ("requires_approval", models.BooleanField(default=False)),
                ("default_priority", models.CharField(choices=[("low", "Basse"), ("normal", "Normale"), ("high", "Haute"), ("critical", "Critique")], default="normal", max_length=10)),
                ("estimated_delivery_days", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("order", models.PositiveSmallIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("category", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="services", to="catalog.servicecategory")),
                ("default_category", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="services", to="tickets.category")),
                ("default_team", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="services", to="accounts.team")),
            ],
            options={
                "ordering": ["order", "name"],
            },
        ),
        migrations.CreateModel(
            name="ServiceField",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.SlugField(max_length=60)),
                ("label", models.CharField(max_length=160)),
                ("field_type", models.CharField(choices=[("text", "Texte court"), ("textarea", "Texte long"), ("select", "Liste déroulante"), ("number", "Nombre"), ("date", "Date"), ("checkbox", "Case à cocher"), ("email", "Email")], default="text", max_length=16)),
                ("required", models.BooleanField(default=False)),
                ("options", models.JSONField(blank=True, default=list)),
                ("placeholder", models.CharField(blank=True, max_length=200)),
                ("help_text", models.CharField(blank=True, max_length=240)),
                ("order", models.PositiveSmallIntegerField(default=0)),
                ("service", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="fields", to="catalog.service")),
            ],
            options={
                "ordering": ["order", "id"],
                "unique_together": {("service", "key")},
            },
        ),
    ]
