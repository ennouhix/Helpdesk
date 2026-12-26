import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("assets", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="asset",
            name="criticality",
            field=models.CharField(
                choices=[("low", "Faible"), ("normal", "Normale"), ("high", "Haute"), ("critical", "Critique")],
                db_index=True, default="normal", max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="asset",
            name="vendor",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name="asset",
            name="retired_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="AssetRelation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("relation_type", models.CharField(
                    choices=[
                        ("depends_on", "Dépend de"),
                        ("runs_on", "S'exécute sur"),
                        ("hosted_on", "Hébergé sur"),
                        ("connects_to", "Connecté à"),
                        ("backed_up_by", "Sauvegardé par"),
                    ],
                    default="depends_on", max_length=16,
                )),
                ("note", models.CharField(blank=True, max_length=240)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("asset", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="outgoing_relations", to="assets.asset")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="asset_relations_created", to=settings.AUTH_USER_MODEL)),
                ("related_asset", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="incoming_relations", to="assets.asset")),
            ],
            options={
                "ordering": ["-created_at", "-id"],
            },
        ),
        migrations.AddConstraint(
            model_name="assetrelation",
            constraint=models.UniqueConstraint(fields=("asset", "related_asset", "relation_type"), name="uniq_asset_relation"),
        ),
        migrations.AddConstraint(
            model_name="assetrelation",
            constraint=models.CheckConstraint(check=models.Q(("asset", models.F("related_asset")), _negated=True), name="asset_relation_no_self"),
        ),
        migrations.AddIndex(
            model_name="assetrelation",
            index=models.Index(fields=["asset", "relation_type"], name="assets_asse_asset_i_6b2425_idx"),
        ),
        migrations.AddIndex(
            model_name="assetrelation",
            index=models.Index(fields=["related_asset", "relation_type"], name="assets_asse_related_96a22d_idx"),
        ),
    ]
